"""The box's device, which all its entities share."""

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from custom_components.salt_fiber import SaltFiberCoordinator
from custom_components.salt_fiber.const import DOMAIN, MANUFACTURER, MODEL


class FiberEntity(CoordinatorEntity[SaltFiberCoordinator]):
    """An entity of the box.  Its unique id is the entry's (the box's fiber
    MAC) and a key, which must not change, or the entity would lose its
    history."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SaltFiberCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        box_id = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{box_id}_{key}"
        mac = coordinator.data.status.mac
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, box_id)},
            connections={(CONNECTION_NETWORK_MAC, mac.lower())} if mac else set(),
            name=MODEL,
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=coordinator.client.firmware,
            configuration_url=coordinator.client.base,
        )
