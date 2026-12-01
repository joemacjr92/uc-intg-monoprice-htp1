"""Tests for the HTP-1 Number entities.

These tests are kept on tests-and-docs. The test-only branch intentionally does
not carry the Number implementation; module-level importorskip lets the suite
remain usable there while enabling the tests when paired with the feature source.
"""

import pytest

number_module = pytest.importorskip("intg_monoprice_htp1.number")

from ucapi import StatusCodes
from ucapi.number import Attributes, Commands, States

HTP1Number = number_module.HTP1Number


class FakeEvents:
    def __init__(self):
        self.listeners = []

    def on(self, _event, callback):
        self.listeners.append(callback)


class FakeDevice:
    def __init__(self, value=-3):
        self.events = FakeEvents()
        self.is_connected = True
        self.log_id = "test"
        self.value = value
        self.write_calls = []
        self.adjust_calls = []

    def get_number_value(self, _control):
        return self.value

    async def set_number_value(self, control, value):
        self.write_calls.append((control, value))
        return True

    async def adjust_number_value(self, control, direction, step=None):
        self.adjust_calls.append((control, direction, step))
        return True


def make_number(device):
    entity = HTP1Number(
        "number.test.seat_shaker_trim",
        "Test Seat Shaker Trim",
        device,
        "seat_shaker_trim",
        -24,
        6,
        1,
        0,
    )
    # Framework API wiring is supplied by the driver in production.
    entity.update = lambda *_args, **_kwargs: None
    return entity


@pytest.mark.asyncio
async def test_number_sync_reads_live_value_without_writing_to_device():
    device = FakeDevice(value=-7)
    entity = make_number(device)

    await entity.sync_state()

    assert entity.attributes[Attributes.STATE] == States.ON
    assert entity.attributes[Attributes.VALUE] == -7
    assert device.write_calls == []


@pytest.mark.asyncio
async def test_number_subscriber_publishes_out_of_band_device_updates():
    device = FakeDevice(value=-7)
    entity = make_number(device)

    device.value = -4
    assert len(device.events.listeners) == 1
    await device.events.listeners[0]()

    assert entity.attributes[Attributes.VALUE] == -4


@pytest.mark.asyncio
async def test_number_becomes_unavailable_when_device_disconnects():
    device = FakeDevice()
    entity = make_number(device)
    device.is_connected = False

    await entity.sync_state()

    assert entity.attributes[Attributes.STATE] == States.UNAVAILABLE
    assert entity.attributes[Attributes.VALUE] is None


@pytest.mark.asyncio
async def test_valid_set_value_command_delegates_absolute_target_to_device():
    device = FakeDevice()
    entity = make_number(device)

    result = await entity._handle_command(
        entity, Commands.SET_VALUE, {"value": -8}
    )

    assert result == StatusCodes.OK
    assert device.write_calls == [("seat_shaker_trim", -8)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value",
    [
        -25,
        7,
        -7.5,
        True,
        "3",
        None,
        float("nan"),
        float("inf"),
        -float("inf"),
    ],
)
async def test_invalid_set_value_is_rejected_without_device_write(value):
    device = FakeDevice()
    entity = make_number(device)

    result = await entity._handle_command(
        entity, Commands.SET_VALUE, {"value": value}
    )

    assert result == StatusCodes.BAD_REQUEST
    assert device.write_calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("command", "direction"),
    [(Commands.INCREMENT, 1), (Commands.DECREMENT, -1)],
)
async def test_increment_and_decrement_delegate_to_device(command, direction):
    device = FakeDevice()
    entity = make_number(device)

    result = await entity._handle_command(entity, command, {})

    assert result == StatusCodes.OK
    assert device.adjust_calls == [("seat_shaker_trim", direction, None)]
    assert device.write_calls == []


@pytest.mark.asyncio
async def test_increment_and_decrement_accept_valid_step_override():
    device = FakeDevice()
    entity = make_number(device)

    result = await entity._handle_command(
        entity, Commands.INCREMENT, {"step": 2}
    )

    assert result == StatusCodes.OK
    assert device.adjust_calls == [("seat_shaker_trim", 1, 2)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "params",
    [
        {"step": 0},
        {"step": -1},
        {"step": 0.5},
        {"step": 1e-9},
        {"step": True},
        {"step": "1"},
    ],
)
async def test_increment_rejects_invalid_step_overrides(params):
    device = FakeDevice()
    entity = make_number(device)

    result = await entity._handle_command(
        entity, Commands.INCREMENT, params
    )

    assert result == StatusCodes.BAD_REQUEST
    assert device.adjust_calls == []


@pytest.mark.asyncio
async def test_increment_rejects_non_dictionary_params():
    device = FakeDevice()

    result = await make_number(device)._handle_command(
        None, Commands.INCREMENT, ["invalid"]
    )

    assert result == StatusCodes.BAD_REQUEST


@pytest.mark.asyncio
async def test_increment_accepts_explicit_none_as_default_step():
    device = FakeDevice()
    entity = make_number(device)

    result = await entity._handle_command(
        entity, Commands.INCREMENT, {"step": None}
    )

    assert result == StatusCodes.OK
    assert device.adjust_calls == [("seat_shaker_trim", 1, None)]


@pytest.mark.asyncio
async def test_increment_accepts_large_finite_step_override_for_device_clamping():
    device = FakeDevice()
    entity = make_number(device)

    result = await entity._handle_command(
        entity, Commands.INCREMENT, {"step": 1e308}
    )

    assert result == StatusCodes.OK
    assert device.adjust_calls == [("seat_shaker_trim", 1, 1e308)]
