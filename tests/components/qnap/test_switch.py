"""Regression tests for QNAP Container Station switches."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from qnap_client.models import Container


@pytest.mark.usefixtures("mock_qnap_client")
async def test_container_switch_uses_current_container_after_refresh(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
    mock_container_station: MagicMock,
) -> None:
    """Retain the switch when the same container name has new runtime data."""
    original = Container(
        id="original-container",
        name="test-app",
        state="running",
        image="example/image",
        type="docker",
    )
    replacement = Container(
        id="replacement-container",
        name=original.name,
        state="stopped",
        image=original.image,
        type="lxc",
    )
    mock_container_station.get_containers.return_value = [original]
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    def switches() -> list[er.RegistryEntry]:
        return [
            entry
            for entry in er.async_entries_for_config_entry(
                entity_registry, mock_config_entry.entry_id
            )
            if entry.domain == SWITCH_DOMAIN
        ]

    (initial,) = switches()
    assert (
        initial.unique_id == f"{mock_config_entry.unique_id}_container_{original.name}"
    )
    state = hass.states.get(initial.entity_id)
    assert state is not None and state.state == STATE_ON

    mock_container_station.get_containers.return_value = [replacement]
    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    (current,) = switches()
    assert current.id == initial.id
    assert current.unique_id == initial.unique_id
    assert current.entity_id == initial.entity_id
    state = hass.states.get(initial.entity_id)
    assert state is not None and state.state == STATE_OFF
    assert state.attributes["container_id"] == replacement.id[:12]
    assert state.attributes["container_type"] == replacement.type

    for action, service in (
        (mock_container_station.start_container, SERVICE_TURN_ON),
        (mock_container_station.stop_container, SERVICE_TURN_OFF),
    ):
        await hass.services.async_call(
            SWITCH_DOMAIN, service, {ATTR_ENTITY_ID: initial.entity_id}, blocking=True
        )
        action.assert_awaited_once_with(replacement.id, replacement.type)
        action.reset_mock()

    mock_container_station.get_containers.return_value = []
    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    for service in (SERVICE_TURN_ON, SERVICE_TURN_OFF):
        with pytest.raises(HomeAssistantError, match="no longer exists"):
            await hass.services.async_call(
                SWITCH_DOMAIN,
                service,
                {ATTR_ENTITY_ID: initial.entity_id},
                blocking=True,
            )
    mock_container_station.start_container.assert_not_called()
    mock_container_station.stop_container.assert_not_called()
