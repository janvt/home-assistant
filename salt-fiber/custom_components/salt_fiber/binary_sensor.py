"""Whether the fiber link is up."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from custom_components.salt_fiber import SaltFiberConfigEntry, SaltFiberCoordinator
from custom_components.salt_fiber.entity import FiberEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SaltFiberConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([FiberLinkSensor(entry.runtime_data)])


class FiberLinkSensor(FiberEntity, BinarySensorEntity):
    """On while the box sees light on the fiber.  A drop between two reads
    does not show here; it shows in Connected since."""

    _attr_translation_key = "link"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: SaltFiberCoordinator) -> None:
        super().__init__(coordinator, "link")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.status.link

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        status = self.coordinator.data.status
        return {"upstream": status.upstream, "downstream": status.downstream}
