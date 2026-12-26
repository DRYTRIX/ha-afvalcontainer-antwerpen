"""Calendar of past and expected emptyings."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import SERVICE_EMPTYING, BalanceData, expected_emptyings
from .coordinator import AfvalcontainerConfigEntry, AfvalcontainerCoordinator
from .entity import AfvalcontainerEntity

PARALLEL_UPDATES = 0
# How far ahead expected emptyings are shown.
FORECAST_DAYS = 120

_TEXT = {
    "nl": ("Lediging", "Verwachte lediging", "Verwacht volgens het ledigingsritme"),
    "en": ("Emptying", "Expected emptying", "Expected from the emptying rhythm"),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AfvalcontainerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the calendar."""
    async_add_entities([EmptyingsCalendar(entry.runtime_data)])


def _label(data: BalanceData, container: str | None) -> str:
    if container is None:
        return ""
    info = data.containers.get(container)
    return f" {info.label}" if info else f" …{container[-4:]}"


class EmptyingsCalendar(AfvalcontainerEntity, CalendarEntity):
    """Emptyings from the history, plus the ones expected from each container's rhythm."""

    _attr_translation_key = "emptyings"

    def __init__(self, coordinator: AfvalcontainerCoordinator) -> None:
        """Initialise the calendar."""
        super().__init__(coordinator, "emptyings")

    def _events(self) -> list[CalendarEvent]:
        data = self.coordinator.data
        if data is None:
            return []
        done, expected_text, description = _TEXT.get(
            self.hass.config.language.split("-")[0], _TEXT["en"]
        )
        events = []
        for row in data.rows_for(SERVICE_EMPTYING):
            if row.date is None:
                continue
            details = [f"{row.weight_kg:g} kg" if row.weight_kg is not None else None]
            if row.cost_eur is not None:
                details.append(f"€ {row.cost_eur:.2f}")
            events.append(
                CalendarEvent(
                    start=row.date,
                    end=row.date + timedelta(days=1),
                    summary=f"{done}{_label(data, row.container)}",
                    description=", ".join(d for d in details if d) or None,
                    uid=row.id,
                )
            )
        today = dt_util.now().date()
        synced = self.coordinator.last_success
        synced_on = dt_util.as_local(synced).date() if synced else today
        expected, _ = expected_emptyings(
            data.history, synced_on, today + timedelta(days=FORECAST_DAYS)
        )
        for container, day, cost in expected:
            if day < today:
                continue  # passed while offline: not confirmed, not shown as history
            events.append(
                CalendarEvent(
                    start=day,
                    end=day + timedelta(days=1),
                    summary=f"{expected_text}{_label(data, container)}",
                    description=f"{description} (± € {cost:.2f})",
                    uid=f"expected-{container}-{day.isoformat()}",
                )
            )
        events.sort(key=lambda event: event.start)
        return events

    @property
    def event(self) -> CalendarEvent | None:
        """The current or next emptying."""
        today = dt_util.now().date()
        return next((e for e in self._events() if e.end > today), None)  # type: ignore[operator]

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the emptyings between two moments."""
        start: date = dt_util.as_local(start_date).date()
        end: date = dt_util.as_local(end_date).date()
        return [e for e in self._events() if e.end > start and e.start <= end]  # type: ignore[operator]
