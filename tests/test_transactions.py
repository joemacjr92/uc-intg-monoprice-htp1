"""Focused tests for the Phase 5 transaction coordinator extraction.

These tests run against a selected implementation ref while remaining on
`tests-and-docs`, keeping QA assets out of the integration source branch.
"""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from intg_monoprice_htp1.config import HTP1Config
from intg_monoprice_htp1.device import DiracLifecycleState, HTP1Device

try:
    from intg_monoprice_htp1.transactions import HTP1TransactionCoordinator
except ImportError:
    pytest.skip(
        "Transaction coordinator extraction is only present on Phase 5 implementation refs",
        allow_module_level=True,
    )


def make_device(
    state=None,
    *,
    refresh_timeout=0.02,
    convergence_timeout=0.01,
    post_readback_convergence_timeout=0.02,
):
    """Build a lightweight device without starting framework/WebSocket services."""
    device = HTP1Device.__new__(HTP1Device)
    device._device_config = HTP1Config("test", "Test HTP-1", "127.0.0.1")
    device._state = state if state is not None else {"volume": -30, "cal": {}}
    device._state_ready = asyncio.Event()
    device._connection_generation = 1
    device._is_connected = True
    device._ws = object()
    device._dirac_lifecycle_state = None
    device._invalidate_state = Mock()
    device.send_message = AsyncMock(return_value=True)
    device._transactions = HTP1TransactionCoordinator(
        device,
        state_refresh_timeout=refresh_timeout,
        write_convergence_timeout=convergence_timeout,
        post_readback_convergence_timeout=post_readback_convergence_timeout,
    )
    device._transaction_lock = device._transactions.lock
    device._state_update_event = device._transactions.state_update_event
    device._state_update_paths = device._transactions.state_update_paths
    return device


def test_device_and_coordinator_share_one_lock_and_update_channel():
    device = make_device()
    coordinator = device._transactions

    assert device._transaction_lock is coordinator.lock
    assert device._state_update_event is coordinator.state_update_event
    assert device._state_update_paths is coordinator.state_update_paths
    assert device._ensure_transactions() is coordinator


@pytest.mark.asyncio
async def test_handle_message_routes_receiver_updates_to_coordinator():
    device = make_device({"volume": -30})
    coordinator = device._transactions
    device._volume_state_timestamps = {}
    device._clock = lambda: 1.0
    device._dirac_update_event = asyncio.Event()
    device._dirac_request_id = None
    device._dirac_request_slot = None
    device._parse_state = Mock()
    device.push_update = Mock()

    await device.handle_message(
        'msoupdate [{"op":"replace","path":"/volume","value":-29}]'
    )

    assert device._state["volume"] == -29
    assert coordinator.state_update_paths == {"/volume"}
    assert coordinator.state_update_event.is_set()
    assert device._dirac_update_event.is_set()
    device._parse_state.assert_called_once_with()
    device.push_update.assert_called_once_with()


@pytest.mark.asyncio
async def test_handle_message_routes_receiver_errors_to_coordinator():
    device = make_device({"volume": -30})
    coordinator = device._transactions
    await device.handle_message("error invalid receiver state")

    assert coordinator.error == "invalid receiver state"
    assert coordinator.state_update_event.is_set()


def test_coordinator_owns_receiver_update_and_error_notifications():
    device = make_device()
    coordinator = device._transactions

    coordinator.notify_state_update(["/volume", "/cal/vpl"])
    assert coordinator.state_update_paths == {"/volume", "/cal/vpl"}
    assert coordinator.state_update_event.is_set()

    coordinator.state_update_event.clear()
    coordinator.notify_receiver_error("receiver rejected command")
    assert coordinator.error == "receiver rejected command"
    assert coordinator.state_update_event.is_set()

    coordinator.state_update_event.clear()
    coordinator.wake_waiters()
    assert coordinator.state_update_event.is_set()


def test_device_compatibility_properties_delegate_error_and_timeout():
    device = make_device()
    coordinator = device._transactions

    device._transaction_error = "receiver rejected command"
    device._write_convergence_timeout = 0.25

    assert coordinator.error == "receiver rejected command"
    assert coordinator.write_convergence_timeout == 0.25
    coordinator.error = None
    coordinator.write_convergence_timeout = 0.5
    assert device._transaction_error is None
    assert device._write_convergence_timeout == 0.5


@pytest.mark.parametrize(
    ("state", "path", "expected"),
    [
        ({"a": {"b/c": [{"~key": 7}]}}, "/a/b~1c/0/~0key", 7),
        ([{"value": None}], "/0/value", None),
        ({"present": 0}, "/present", 0),
    ],
)
def test_json_pointer_reads_nested_escaped_list_and_null_values(state, path, expected):
    assert HTP1TransactionCoordinator.json_pointer_value(state, path) == expected


@pytest.mark.parametrize("path", ["", "a/b", "/missing", "/items/3", "/items/nope", "/bad~2escape"])
def test_json_pointer_returns_missing_for_invalid_or_absent_paths(path):
    assert (
        HTP1TransactionCoordinator.json_pointer_value({"items": [1]}, path)
        is HTP1TransactionCoordinator.MISSING
    )


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("/a", "/a", True),
        ("/a", "/a/b", True),
        ("/a/b", "/a", True),
        ("/a", "/ab", False),
        ("/a/b", "/a/c", False),
    ],
)
def test_json_pointer_path_overlap_is_segment_aware(first, second, expected):
    assert HTP1TransactionCoordinator.paths_overlap(first, second) is expected


def test_mismatch_detection_checks_only_touched_paths_and_missing_values():
    device = make_device({"a": 1, "unrelated": "changed"})
    coordinator = device._transactions
    expected = {"a": 2, "unrelated": "original"}

    assert coordinator.mismatch_path(expected, [{"path": "/a"}]) == "/a"
    device._state["a"] = 2
    assert coordinator.mismatch_path(expected, [{"path": "/a"}]) is None
    assert coordinator.matches_state(expected, [{"path": "/a"}]) is True

    del device._state["a"]
    assert coordinator.mismatch_path(expected, [{"path": "/a"}]) == "/a"


@pytest.mark.asyncio
async def test_execute_accepts_matching_live_patch_without_full_refresh():
    device = make_device({"volume": -30})
    coordinator = device._transactions

    async def send(message):
        assert message.startswith("changemso ")
        device._state["volume"] = -29
        device._state_update_paths.add("/volume")
        device._state_update_event.set()
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -29}],
        refresh_after_update=False,
    )

    assert result is True
    device.send_message.assert_awaited_once()
    assert device._state["volume"] == -29
    assert coordinator.error is None



@pytest.mark.asyncio
async def test_coordinator_does_not_delegate_transaction_logic_back_to_device():
    """Coordinator internals stay inside the coordinator, not legacy device wrappers."""
    device = make_device({"volume": -30})
    coordinator = device._transactions

    async def send(message):
        assert message.startswith("changemso ")
        device._state["volume"] = -29
        coordinator.state_update_paths.add("/volume")
        coordinator.state_update_event.set()
        return True

    device.send_message = AsyncMock(side_effect=send)

    # These legacy device helpers remain available to existing callers/tests,
    # but the coordinator must not use them internally.
    device._transaction_matches_state = Mock(
        side_effect=AssertionError("coordinator called device match wrapper")
    )
    device._transaction_mismatch_path = Mock(
        side_effect=AssertionError("coordinator called device mismatch wrapper")
    )
    device._paths_overlap = Mock(
        side_effect=AssertionError("coordinator called device path wrapper")
    )
    device._json_pointer_value = Mock(
        side_effect=AssertionError("coordinator called device JSON Pointer wrapper")
    )
    device._wait_for_transaction_update_locked = AsyncMock(
        side_effect=AssertionError("coordinator called device wait wrapper")
    )
    device._refresh_state_locked = AsyncMock(
        side_effect=AssertionError("coordinator called device refresh wrapper")
    )

    result = await coordinator.execute_locked(
        [{"op": "replace", "path": "/volume", "value": -29}],
        refresh_after_update=False,
    )

    assert result is True
    device._transaction_matches_state.assert_not_called()
    device._transaction_mismatch_path.assert_not_called()
    device._paths_overlap.assert_not_called()
    device._json_pointer_value.assert_not_called()
    device._wait_for_transaction_update_locked.assert_not_awaited()
    device._refresh_state_locked.assert_not_awaited()
    device.send_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_coordinator_uses_only_the_explicit_device_boundary():
    """Transaction logic must not depend on HTP1Device's private transport fields."""

    class BoundaryDevice:
        __slots__ = (
            "transaction_state",
            "transaction_commands_blocked",
            "log_id",
            "coordinator",
            "refresh_timeout",
        )

        def __init__(self):
            self.transaction_state = {"volume": -30}
            self.transaction_commands_blocked = False
            self.log_id = "Boundary HTP-1"
            self.coordinator = None
            self.refresh_timeout = None

        async def send_message(self, message):
            assert message.startswith("changemso ")
            self.transaction_state["volume"] = -29
            self.coordinator.state_update_paths.add("/volume")
            self.coordinator.state_update_event.set()
            return True

        async def refresh_transaction_state(self, timeout):
            self.refresh_timeout = timeout
            return True

    device = BoundaryDevice()
    coordinator = HTP1TransactionCoordinator(
        device,
        state_refresh_timeout=0.125,
        write_convergence_timeout=0.01,
    )
    device.coordinator = coordinator

    result = await coordinator.execute_locked(
        [{"op": "replace", "path": "/volume", "value": -29}],
        refresh_after_update=False,
    )

    assert result is True
    assert device.transaction_state["volume"] == -29
    assert await coordinator.refresh_state_locked() is True
    assert device.refresh_timeout == 0.125


@pytest.mark.asyncio
async def test_execute_falls_back_to_full_refresh_when_live_patch_is_missing():
    device = make_device({"volume": -30}, convergence_timeout=0.001)

    async def send(message):
        if message == "getmso":
            device._state = {"volume": -29}
            device._state_ready.set()
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -29}],
        refresh_after_update=False,
    )

    assert result is True
    assert [call.args[0] for call in device.send_message.await_args_list] == [
        'changemso [{"op":"replace","path":"/volume","value":-29}]',
        "getmso",
    ]


@pytest.mark.asyncio
async def test_execute_rejects_receiver_error_without_refreshing():
    device = make_device({"volume": -30})

    async def send(message):
        assert message.startswith("changemso ")
        device._transaction_error = "invalid receiver state"
        device._state_update_event.set()
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -29}]
    )

    assert result is False
    device.send_message.assert_awaited_once()
    assert device._transaction_error == "invalid receiver state"


@pytest.mark.asyncio
async def test_execute_rejects_send_failure_without_waiting_or_refreshing():
    device = make_device({"volume": -30})
    device.send_message = AsyncMock(return_value=False)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -29}]
    )

    assert result is False
    device.send_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_refresh_rejects_disconnected_device_and_invalidates_snapshot():
    device = make_device()
    device._is_connected = False

    result = await device._refresh_state_locked()

    assert result is False
    device.send_message.assert_not_awaited()
    device._invalidate_state.assert_called_once_with("cannot refresh while disconnected")


@pytest.mark.asyncio
async def test_refresh_rejects_connection_generation_change_during_request():
    device = make_device()

    async def send(message):
        assert message == "getmso"
        device._state_ready.set()
        device._connection_generation += 1
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._refresh_state_locked()

    assert result is False
    device._invalidate_state.assert_called_once_with(
        "connection changed during state refresh"
    )


@pytest.mark.asyncio
async def test_refresh_times_out_and_invalidates_unconfirmed_snapshot():
    device = make_device(refresh_timeout=0.001)
    device.send_message = AsyncMock(return_value=True)

    result = await device._refresh_state_locked()

    assert result is False
    device._invalidate_state.assert_called_once_with(
        "timed out waiting for fresh receiver state"
    )


@pytest.mark.asyncio
async def test_refresh_accepts_full_state_from_current_connection():
    device = make_device()

    async def send(message):
        assert message == "getmso"
        device._state = {"volume": -28}
        device._state_ready.set()
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._refresh_state_locked()

    assert result is True
    assert device._state == {"volume": -28}
    device._invalidate_state.assert_not_called()


@pytest.mark.asyncio
async def test_concurrent_callers_serialize_through_the_shared_device_lock():
    device = make_device({"volume": -30})
    entered = []
    release_first = asyncio.Event()

    async def transaction(value):
        async with device._transaction_lock:
            entered.append(value)
            if value == 1:
                await release_first.wait()

    first = asyncio.create_task(transaction(1))
    await asyncio.sleep(0)
    second = asyncio.create_task(transaction(2))
    await asyncio.sleep(0)

    assert entered == [1]
    release_first.set()
    await asyncio.gather(first, second)
    assert entered == [1, 2]



def prepare_message_handling(device):
    """Initialize the device fields used by handle_message in coordinator tests."""
    device._volume_state_timestamps = {}
    device._clock = lambda: 1.0
    device._dirac_update_event = asyncio.Event()
    device._dirac_request_id = None
    device._dirac_request_slot = None
    device._parse_state = Mock()
    device.push_update = Mock()


@pytest.mark.asyncio
async def test_late_volume_patch_after_stale_full_snapshot_confirms_convergence():
    """A matching live echo after stale getmso readback confirms the volume write."""
    device = make_device(
        {"volume": -20},
        convergence_timeout=0.001,
        post_readback_convergence_timeout=0.05,
    )
    prepare_message_handling(device)
    messages = []

    async def deliver_late_update():
        await asyncio.sleep(0.005)
        await device.handle_message(
            'msoupdate [{"op":"replace","path":"/volume","value":-15}]'
        )

    async def send(message):
        messages.append(message)
        if message == "getmso":
            # The full-state response is stale; the live echo follows it.
            await device.handle_message('mso {"volume": -20}')
            asyncio.create_task(deliver_late_update())
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -15}]
    )

    assert result is True
    assert device._state == {"volume": -15}
    assert messages == [
        'changemso [{"op":"replace","path":"/volume","value":-15}]',
        "getmso",
    ]
    assert sum(message.startswith("changemso ") for message in messages) == 1


@pytest.mark.parametrize(
    "late_update",
    [
        'msoupdate [{"op":"replace","path":"/volume","value":-14}]',
        'msoupdate [{"op":"replace","path":"/mute","value":true}]',
    ],
    ids=["wrong-volume-value", "unrelated-path"],
)
@pytest.mark.asyncio
async def test_late_nonconvergent_or_unrelated_patch_does_not_confirm_volume_write(late_update):
    """A late patch must touch volume and leave the requested value in receiver state."""
    device = make_device(
        {"volume": -20, "mute": False},
        convergence_timeout=0.001,
        post_readback_convergence_timeout=0.01,
    )
    prepare_message_handling(device)
    messages = []

    async def deliver_late_update():
        await asyncio.sleep(0.002)
        await device.handle_message(late_update)

    async def send(message):
        messages.append(message)
        if message == "getmso":
            await device.handle_message('mso {"volume": -20, "mute": false}')
            asyncio.create_task(deliver_late_update())
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -15}]
    )

    assert result is False
    assert device._state["volume"] != -15
    assert messages == [
        'changemso [{"op":"replace","path":"/volume","value":-15}]',
        "getmso",
    ]
    assert sum(message.startswith("changemso ") for message in messages) == 1


@pytest.mark.asyncio
async def test_genuinely_unapplied_volume_write_remains_failed_without_retry():
    """A receiver that never applies the requested value must remain a failure."""
    device = make_device(
        {"volume": -20},
        convergence_timeout=0.001,
        post_readback_convergence_timeout=0.005,
    )
    prepare_message_handling(device)
    messages = []

    async def send(message):
        messages.append(message)
        if message == "getmso":
            await device.handle_message('mso {"volume": -20}')
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -15}]
    )

    assert result is False
    assert device._state == {"volume": -20}
    assert messages == [
        'changemso [{"op":"replace","path":"/volume","value":-15}]',
        "getmso",
    ]
    assert sum(message.startswith("changemso ") for message in messages) == 1


@pytest.mark.asyncio
async def test_late_matching_patch_does_not_relax_non_volume_transaction_verification():
    """Late convergence remains volume-only; other paths keep strict readback."""
    device = make_device(
        {"mute": False},
        convergence_timeout=0.001,
        post_readback_convergence_timeout=0.05,
    )
    prepare_message_handling(device)
    messages = []

    async def deliver_late_update():
        await asyncio.sleep(0.002)
        await device.handle_message(
            'msoupdate [{"op":"replace","path":"/mute","value":true}]'
        )

    async def send(message):
        messages.append(message)
        if message == "getmso":
            await device.handle_message('mso {"mute": false}')
            asyncio.create_task(deliver_late_update())
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/mute", "value": True}]
    )
    # The non-volume transaction has already failed before this late patch is
    # processed; the event may still reconcile the device cache afterward.
    await asyncio.sleep(0.005)

    assert result is False
    assert device._state["mute"] is True
    assert messages == [
        'changemso [{"op":"replace","path":"/mute","value":true}]',
        "getmso",
    ]


@pytest.mark.asyncio
async def test_default_transaction_requires_authoritative_full_snapshot_match():
    device = make_device({"volume": -30})

    async def send(message):
        if message.startswith("changemso "):
            device._state["volume"] = -29
            device._state_update_paths.add("/volume")
            device._state_update_event.set()
        elif message == "getmso":
            # Simulate a stale or rejected full-state readback despite a live patch.
            device._state = {"volume": -30}
            device._state_ready.set()
        return True

    device.send_message = AsyncMock(side_effect=send)

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -29}]
    )

    assert result is False
    assert [call.args[0] for call in device.send_message.await_args_list] == [
        'changemso [{"op":"replace","path":"/volume","value":-29}]',
        "getmso",
    ]


@pytest.mark.asyncio
async def test_invalid_patch_is_rejected_before_any_receiver_write():
    device = make_device({"volume": -30})

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/missing/child", "value": -29}]
    )

    assert result is False
    device.send_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_empty_transaction_is_a_noop_even_without_receiver_state():
    device = make_device(state=None)
    device._state = None

    result = await device._execute_transaction_locked([])

    assert result is True
    device.send_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_transaction_is_blocked_during_dirac_unless_explicitly_allowed():
    device = make_device({"volume": -30})
    device._dirac_lifecycle_state = DiracLifecycleState.APPLYING

    result = await device._execute_transaction_locked(
        [{"op": "replace", "path": "/volume", "value": -29}]
    )

    assert result is False
    device.send_message.assert_not_awaited()
