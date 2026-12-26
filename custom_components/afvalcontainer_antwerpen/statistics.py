"""Long-term statistics of the emptyings, imported at their real dates.

Sensors only change when Home Assistant polls, so their history shows an
emptying on the day it was noticed. These external statistics put the weight
and cost on the day of the emptying itself, for the statistics graph card and
the energy-style dashboards.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time
from typing import Final

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.const import CURRENCY_EURO, UnitOfMass
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util, slugify
from homeassistant.util.unit_conversion import MassConverter

from .api import SERVICE_EMPTYING, HistoryRow
from .const import DOMAIN

WEIGHT: Final = "emptying_weight"
COST: Final = "emptying_cost"


def daily_totals(history: Iterable[HistoryRow]) -> list[tuple[date, float, float]]:
    """Return (day, kg, €) per emptying day, oldest first."""
    days: dict[date, list[float]] = {}
    for row in history:
        if row.service != SERVICE_EMPTYING or row.date is None:
            continue
        totals = days.setdefault(row.date, [0.0, 0.0])
        totals[0] += row.weight_kg or 0.0
        totals[1] += row.cost_eur or 0.0
    return [(day, kg, eur) for day, (kg, eur) in sorted(days.items())]


def statistic_id(key: str, kind: str) -> str:
    """External statistic id, e.g. ``afvalcontainer_antwerpen:abc123_emptying_weight``."""
    return f"{DOMAIN}:{slugify(key)}_{kind}"


@callback
def async_import_statistics(
    hass: HomeAssistant, key: str, name: str, history: Iterable[HistoryRow]
) -> bool:
    """Import (or overwrite) the emptying statistics. Returns False without a recorder."""
    if "recorder" not in hass.config.components:
        return False
    totals = daily_totals(history)
    if not totals:
        return True
    weight: list[StatisticData] = []
    cost: list[StatisticData] = []
    kg_sum = eur_sum = 0.0
    for day, kg, eur in totals:
        # Local midnight: on the hour, as the recorder requires.
        start = datetime.combine(day, time(), dt_util.get_default_time_zone())
        kg_sum += kg
        eur_sum += eur
        weight.append(StatisticData(start=start, state=kg, sum=round(kg_sum, 3)))
        cost.append(StatisticData(start=start, state=eur, sum=round(eur_sum, 2)))
    for kind, label, unit, unit_class, rows in (
        (WEIGHT, "emptying weight", UnitOfMass.KILOGRAMS, MassConverter.UNIT_CLASS, weight),
        (COST, "emptying cost", CURRENCY_EURO, None, cost),
    ):
        async_add_external_statistics(
            hass,
            StatisticMetaData(
                mean_type=StatisticMeanType.NONE,
                has_sum=True,
                name=f"{name} {label}",
                source=DOMAIN,
                statistic_id=statistic_id(key, kind),
                unit_class=unit_class,
                unit_of_measurement=unit,
            ),
            rows,
        )
    return True
