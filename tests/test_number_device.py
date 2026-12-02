"""Device-side Number write and transaction tests.

The tests are stored on tests-and-docs. That branch predates Number support, so
this module skips there and becomes active when run with dev-number-entities.
"""

import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from intg_monoprice_htp1 import device as device_module

if not hasattr(device_module.HTP1Device, "set_number_value"):
    pytest.skip(
        "Number device implementation is only present on dev-number-entities",
        allow_module_level=True,
    )

HTP1Device = device_module.HTP1Device
apply_json_patch = device_module.apply_json_patch


class _TestableHTP1Device(HTP1Device):
    @property
    def log_id(self):
        return "test"

    @property
    def is_connected(self):
        return self.connected

    def _dirac_commands_blocked(self):
        return self.dirac_blocked


def make_device(state=None, *, connected=True, dirac_blocked=False):
    device = _TestableHTP1Device.__new__(_TestableHTP1Device)
    device.connected = connected
    device.dirac_blocked = dirac_blocked
    device._state = state if state is not None else {
        "shaker": {"trim": -3, "lfegain": 4.5, "output": "mono17"},
        "channeltrim": {"channels": {"c": 0.25, "lfe": -1.0}},
    }
    device._transaction_lock = asyncio.Lock()
    return device


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("control", "value", "expected_path"),
    [
        ("seat_shaker_trim", -8, "/shaker/trim"),
        ("seat_shaker_lfe_gain", 8.5, "/shaker/lfegain"),
        ("center_channel_trim", -0.5, "/channeltrim/channels/c"),
        ("main_lfe_channel_trim", 1.25, "/channeltrim/channels/lfe"),
    ],
)
async def test_number_write_uses_one_absolute_replace_on_exact_live_path(
    control, value, expected_path
):
    device = make_device()
    calls = []

    async def execute(operations, *, refresh_after_update=True):
        calls.append((operations, refresh_after_update))
        return True

    device._execute_transaction_locked = execute

    assert await device.set_number_value(control, value) is True
    assert calls == [
        (
            [{"op": "replace", "path": expected_path, "value": value}],
            False,
        )
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("control", "value"),
    [
        ("seat_shaker_trim", -25),
        ("seat_shaker_trim", 6.5),
        ("seat_shaker_lfe_gain", 1.25),
        ("center_channel_trim", 0.1),
        ("main_lfe_channel_trim", 12.25),
        ("center_channel_trim", True),
        ("main_lfe_channel_trim", float("nan")),
        ("seat_shaker_lfe_gain", float("inf")),
    ],
)
async def test_invalid_number_target_is_rejected_before_transaction(control, value):
    device = make_device()
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.set_number_value(control, value) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("output", ["off", " OFF ", None, "", 1, "unknown-output", "mono0", "mono18"])
async def test_seat_shaker_number_write_fails_closed_when_output_is_not_active(output):
    device = make_device()
    device._state["shaker"]["output"] = output
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.set_number_value("seat_shaker_trim", -4) is False
    assert await device.set_number_value("seat_shaker_lfe_gain", 5) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("output", ["mono1", "mono8", "mono16", "mono17"])
async def test_seat_shaker_number_writes_allow_any_valid_mono_output(output):
    device = make_device()
    device._state["shaker"]["output"] = output
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.set_number_value("seat_shaker_trim", -4) is True
    assert await device.set_number_value("seat_shaker_lfe_gain", 5) is True
    assert execute.await_count == 2


@pytest.mark.asyncio
async def test_captured_off_fixture_blocks_seat_shaker_number_writes():
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "htp1_seat_shaker_output_off_mso.json"
    state = json.loads(fixture.read_text(encoding="utf-8"))
    device = make_device(state)
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert state["shaker"]["output"] == "off"
    assert await device.set_number_value("seat_shaker_trim", -4) is False
    assert await device.adjust_number_value("seat_shaker_lfe_gain", 1) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_channel_trim_writes_are_not_gated_by_seat_shaker_output():
    device = make_device()
    device._state["shaker"]["output"] = "off"
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.set_number_value("center_channel_trim", 0.5) is True
    assert await device.set_number_value("main_lfe_channel_trim", -0.75) is True
    assert execute.await_count == 2


@pytest.mark.asyncio
async def test_number_write_is_rejected_while_dirac_is_applying():
    device = make_device(dirac_blocked=True)
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.set_number_value("center_channel_trim", 0.5) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_number_write_is_rejected_when_disconnected():
    device = make_device(connected=False)
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.set_number_value("center_channel_trim", 0.5) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_number_write_requires_a_valid_live_value_at_the_target_path():
    device = make_device()
    del device._state["channeltrim"]["channels"]["c"]
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.set_number_value("center_channel_trim", 0.5) is False
    execute.assert_not_awaited()


def prepare_transaction_device(state):
    device = make_device(state)
    device._state_update_paths = set()
    device._state_update_event = asyncio.Event()
    device._transaction_error = None
    device._write_convergence_timeout = 0.01
    return device


@pytest.mark.asyncio
async def test_matching_out_of_band_update_confirms_number_write_without_getmso():
    device = prepare_transaction_device({"channeltrim": {"channels": {"c": 0.0}}})

    async def send_message(message):
        operations = json.loads(message.removeprefix("changemso "))
        for operation in operations:
            apply_json_patch(
                device._state,
                operation["op"],
                operation["path"],
                operation.get("value"),
            )
            device._state_update_paths.add(operation["path"])
        device._state_update_event.set()
        return True

    device.send_message = send_message
    device._refresh_state_locked = AsyncMock(return_value=True)

    success = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/channeltrim/channels/c", "value": 0.5}],
        refresh_after_update=False,
    )

    assert success is True
    device._refresh_state_locked.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_out_of_band_confirmation_uses_one_getmso_fallback():
    device = prepare_transaction_device({"channeltrim": {"channels": {"c": 0.0}}})

    async def send_message(_message):
        return True

    async def refresh_state():
        device._state["channeltrim"]["channels"]["c"] = 0.5
        return True

    device.send_message = send_message
    if hasattr(device, "_ensure_transactions"):
        # Phase 5 owns refresh coordination directly; earlier implementation
        # refs still route this call through the device compatibility adapter.
        coordinator = device._ensure_transactions()
        coordinator.refresh_state_locked = AsyncMock(side_effect=refresh_state)
        refresh_mock = coordinator.refresh_state_locked
    else:
        device._refresh_state_locked = AsyncMock(side_effect=refresh_state)
        refresh_mock = device._refresh_state_locked

    success = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/channeltrim/channels/c", "value": 0.5}],
        refresh_after_update=False,
    )

    assert success is True
    refresh_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_idempotent_number_write_does_not_trigger_an_extra_getmso():
    device = prepare_transaction_device({"channeltrim": {"channels": {"c": 0.5}}})
    device.send_message = AsyncMock(return_value=True)
    device._refresh_state_locked = AsyncMock(return_value=True)

    success = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/channeltrim/channels/c", "value": 0.5}],
        refresh_after_update=False,
    )

    assert success is True
    device._refresh_state_locked.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("control", "direction", "expected_path", "expected_value"),
    [
        ("seat_shaker_trim", 1, "/shaker/trim", -2),
        ("seat_shaker_lfe_gain", -1, "/shaker/lfegain", 4.0),
        ("center_channel_trim", 1, "/channeltrim/channels/c", 0.5),
        ("main_lfe_channel_trim", 1, "/channeltrim/channels/lfe", -0.75),
    ],
)
async def test_number_adjustment_uses_configured_step_and_absolute_replace(
    control, direction, expected_path, expected_value
):
    device = make_device()
    calls = []

    async def execute(operations, *, refresh_after_update=True):
        calls.append((operations, refresh_after_update))
        return True

    device._execute_transaction_locked = execute

    assert await device.adjust_number_value(control, direction) is True
    assert calls == [
        (
            [{"op": "replace", "path": expected_path, "value": expected_value}],
            False,
        )
    ]


@pytest.mark.asyncio
async def test_number_adjustment_accepts_step_override_and_clamps_to_maximum():
    device = make_device()
    device._state["channeltrim"]["channels"]["c"] = 11.5
    calls = []

    async def execute(operations, *, refresh_after_update=True):
        calls.append(operations)
        return True

    device._execute_transaction_locked = execute

    assert await device.adjust_number_value("center_channel_trim", 1, 1.0) is True
    assert calls == [
        [{"op": "replace", "path": "/channeltrim/channels/c", "value": 12}]
    ]


@pytest.mark.asyncio
async def test_number_adjustment_clamps_to_minimum_and_avoids_redundant_write():
    device = make_device()
    device._state["shaker"]["trim"] = -24
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.adjust_number_value("seat_shaker_trim", -1) is True
    execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("control", "direction", "step"),
    [
        ("center_channel_trim", 0, None),
        ("center_channel_trim", 2, None),
        ("center_channel_trim", True, None),
        ("center_channel_trim", 1, 0),
        ("center_channel_trim", 1, -0.25),
        ("center_channel_trim", 1, 0.1),
        ("center_channel_trim", 1, 1e-9),
        ("center_channel_trim", 1, True),
        ("center_channel_trim", 1, float("nan")),
        ("center_channel_trim", 1, float("inf")),
    ],
)
async def test_invalid_number_adjustment_is_rejected(control, direction, step):
    device = make_device()
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.adjust_number_value(control, direction, step) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_number_adjustment_rejects_invalid_current_value():
    device = make_device()
    device._state["channeltrim"]["channels"]["c"] = 0.1
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.adjust_number_value("center_channel_trim", 1) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("output", ["off", " OFF ", None, "", "unknown-output", "mono0", "mono18"])
async def test_seat_shaker_adjustment_fails_closed_when_output_is_not_active(output):
    device = make_device()
    device._state["shaker"]["output"] = output
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.adjust_number_value("seat_shaker_trim", 1) is False
    assert await device.adjust_number_value("seat_shaker_lfe_gain", 1) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("output", ["mono1", "mono8", "mono16", "mono17"])
async def test_seat_shaker_adjustments_allow_any_valid_mono_output(output):
    device = make_device()
    device._state["shaker"]["output"] = output
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.adjust_number_value("seat_shaker_trim", 1) is True
    assert await device.adjust_number_value("seat_shaker_lfe_gain", 1) is True
    assert execute.await_count == 2


@pytest.mark.asyncio
async def test_number_adjustment_rejects_dirac_and_disconnected_states():
    for device in (make_device(dirac_blocked=True), make_device(connected=False)):
        execute = AsyncMock(return_value=True)
        device._execute_transaction_locked = execute

        assert await device.adjust_number_value("center_channel_trim", 1) is False
        execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_boundary_adjustment_still_enforces_seat_shaker_output_gate():
    device = make_device()
    device._state["shaker"]["output"] = "off"
    device._state["shaker"]["trim"] = -24
    execute = AsyncMock(return_value=True)
    device._execute_transaction_locked = execute

    assert await device.adjust_number_value("seat_shaker_trim", -1) is False
    execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_number_adjustment_large_step_override_clamps_to_maximum():
    device = make_device()
    calls = []

    async def execute(operations, *, refresh_after_update=True):
        calls.append(operations)
        return True

    device._execute_transaction_locked = execute

    assert await device.adjust_number_value(
        "center_channel_trim", 1, 1e308
    ) is True
    assert calls == [
        [{"op": "replace", "path": "/channeltrim/channels/c", "value": 12}]
    ]
