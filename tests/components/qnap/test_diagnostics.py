"""Verify redaction of identifiers in QNAP diagnostics."""

from dataclasses import asdict
from types import SimpleNamespace

import pytest
from custom_components.qnap.const import (
    CONF_WOL_CANDIDATES,
    CONF_WOL_ENTITIES,
    CONF_WOL_ENTRY_IDS,
    CONF_WOL_MACS,
    CONF_WOL_SUGGESTIONS_DISMISSED,
)
from custom_components.qnap.diagnostics import async_get_config_entry_diagnostics
from homeassistant.components.diagnostics import REDACTED
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_SSL, CONF_USERNAME
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from qnap_client.models import Container, NasData


@pytest.mark.parametrize("last_update_success", [None, False, True])
async def test_diagnostics_redact_wol_options_with_or_without_nas_data(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    qnap_data: NasData,
    last_update_success: bool | None,
) -> None:
    """Redact targets in incomplete, offline and online entry diagnostics."""
    mock_config_entry.add_to_hass(hass)
    example_mac = "02:00:00:00:00:01"
    options = {
        CONF_WOL_CANDIDATES: [{"mac": example_mac, "name": "Example interface"}],
        CONF_WOL_ENTITIES: ["example-entity-registry-id"],
        CONF_WOL_ENTRY_IDS: ["example-config-entry-id"],
        CONF_WOL_MACS: [example_mac],
        CONF_WOL_SUGGESTIONS_DISMISSED: True,
    }
    hass.config_entries.async_update_entry(mock_config_entry, options=options)
    qnap_data.containers.append(
        Container(
            id="example-container-id",
            name="Example service",
            state="running",
            image="registry.example/service:1",
        )
    )
    original = asdict(qnap_data)
    if last_update_success is not None:
        mock_config_entry.runtime_data = SimpleNamespace(
            last_update_success=last_update_success,
            data=qnap_data if last_update_success else None,
        )

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    assert diagnostics["entry"]["options"] == {
        CONF_WOL_CANDIDATES: REDACTED,
        CONF_WOL_ENTITIES: REDACTED,
        CONF_WOL_ENTRY_IDS: REDACTED,
        CONF_WOL_MACS: REDACTED,
        CONF_WOL_SUGGESTIONS_DISMISSED: True,
    }
    assert mock_config_entry.options == options
    assert diagnostics["entry"]["data"][CONF_HOST] == REDACTED
    assert diagnostics["entry"]["data"][CONF_USERNAME] == REDACTED
    assert diagnostics["entry"]["data"][CONF_PASSWORD] == REDACTED
    assert diagnostics["entry"]["data"][CONF_SSL] == mock_config_entry.data[CONF_SSL]
    assert diagnostics["last_update_success"] is last_update_success
    assert asdict(qnap_data) == original
    if last_update_success:
        data = diagnostics["data"]
        assert data.keys() == original.keys()
        assert data["system_info"] == {
            **original["system_info"],
            "name": REDACTED,
            "model": REDACTED,
            "serial_number": REDACTED,
        }
        assert data["network_interfaces"][0] == {
            **original["network_interfaces"][0],
            "name": REDACTED,
            "ip": REDACTED,
            "mac": REDACTED,
            "mask": REDACTED,
        }
        assert data["drives"][0] == {**original["drives"][0], "model": REDACTED}
        assert data["volumes"][0] == {**original["volumes"][0], "name": REDACTED}
        assert data["containers"][0] == {
            **original["containers"][0],
            "id": REDACTED,
            "name": REDACTED,
            "image": REDACTED,
        }
        assert data["cpu"] == original["cpu"]
        assert data["memory"] == original["memory"]
    else:
        assert diagnostics["data"] is None
