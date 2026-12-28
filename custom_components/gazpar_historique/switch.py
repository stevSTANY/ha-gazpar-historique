"""Suivi automatique du prix officiel."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import GazConfigEntry
from .entity import TariffEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: GazConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([AutoPrice(entry.runtime_data, "auto")])


class AutoPrice(TariffEntity, SwitchEntity):
    _attr_name = "Prix automatique"
    _attr_icon = "mdi:cloud-sync"

    @property
    def is_on(self) -> bool:
        return self.coordinator.auto

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.coordinator.auto_details

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_auto(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_auto(False)
