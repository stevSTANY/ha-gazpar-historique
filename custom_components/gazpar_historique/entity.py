"""Base des champs du tarif."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GazCoordinator


class TariffEntity(CoordinatorEntity[GazCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: GazCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"tarif_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "tarif")}, name="Tarif du gaz", entry_type=DeviceEntryType.SERVICE
        )
