"""Serialized HTP-1 state transaction coordination.

This module owns the shared transaction lock and the confirmation lifecycle for
receiver state writes. HTP1Device remains responsible for WebSocket transport,
connection state, and publishing the receiver snapshot.
"""

import asyncio
import copy
import json
import logging
import re
from typing import Any, Protocol

from intg_monoprice_htp1.json_patch import apply_json_patch

_LOG = logging.getLogger(__name__)

STATE_REFRESH_TIMEOUT = 5.0
WRITE_CONVERGENCE_TIMEOUT = 2.0


class _TransactionDevice(Protocol):
    """Explicit HTP-1 device boundary required by transaction coordination."""

    _ws: Any
    _state: dict[str, Any] | None
    _state_ready: asyncio.Event
    _connection_generation: int

    @property
    def is_connected(self) -> bool: ...

    @property
    def log_id(self) -> str: ...

    async def send_message(self, message: str) -> bool: ...

    def _invalidate_state(self, reason: str) -> None: ...

    def _dirac_commands_blocked(self) -> bool: ...


class HTP1TransactionCoordinator:
    """Serialize and verify state-changing operations against the HTP-1."""

    MISSING = object()

    def __init__(
        self,
        device: _TransactionDevice,
        *,
        state_refresh_timeout: float = STATE_REFRESH_TIMEOUT,
        write_convergence_timeout: float = WRITE_CONVERGENCE_TIMEOUT,
    ):
        self.device = device
        self.lock = asyncio.Lock()
        self.state_update_event = asyncio.Event()
        self.state_update_paths: set[str] = set()
        self.error: str | None = None
        self.state_refresh_timeout = state_refresh_timeout
        self.write_convergence_timeout = write_convergence_timeout

    async def refresh_state_locked(self) -> bool:
        """Request a fresh receiver snapshot while holding the transaction lock."""
        device = self.device
        if not device._ws or not device.is_connected:
            device._invalidate_state("cannot refresh while disconnected")
            return False

        generation = device._connection_generation
        device._state_ready.clear()
        if not await device.send_message("getmso"):
            device._invalidate_state("failed to request fresh receiver state")
            return False
        waiter = asyncio.create_task(device._state_ready.wait())
        try:
            done, _pending = await asyncio.wait(
                {waiter}, timeout=self.state_refresh_timeout
            )
            if not done:
                _LOG.warning(
                    "[%s] Timed out waiting for fresh HTP-1 state", device.log_id
                )
                device._invalidate_state("timed out waiting for fresh receiver state")
                return False
            await waiter
        finally:
            if not waiter.done():
                waiter.cancel()
                await asyncio.gather(waiter, return_exceptions=True)

        refreshed = (
            device.is_connected
            and device._connection_generation == generation
            and isinstance(device._state, dict)
        )
        if not refreshed:
            device._invalidate_state("connection changed during state refresh")
        return refreshed

    @staticmethod
    def json_pointer_value(state: Any, path: str) -> Any:
        """Read a JSON Pointer path, returning a sentinel when it is absent."""
        missing = HTP1TransactionCoordinator.MISSING
        if not isinstance(path, str) or not path.startswith("/"):
            return missing
        current = state
        for raw_segment in path[1:].split("/"):
            if re.search(r"~(?![01])", raw_segment):
                return missing
            segment = raw_segment.replace("~1", "/").replace("~0", "~")
            if isinstance(current, dict):
                if segment not in current:
                    return missing
                current = current[segment]
            elif isinstance(current, list):
                if not segment.isdecimal():
                    return missing
                index = int(segment)
                if index >= len(current):
                    return missing
                current = current[index]
            else:
                return missing
        return current

    def mismatch_path(
        self, expected_state: dict[str, Any], operations: list[dict[str, Any]]
    ) -> str | None:
        """Return the first touched path that differs, without logging transient state."""
        device = self.device
        if not isinstance(device._state, dict):
            return "<no state>"
        for path in dict.fromkeys(operation["path"] for operation in operations):
            expected = self.json_pointer_value(expected_state, path)
            actual = self.json_pointer_value(device._state, path)
            if expected is self.MISSING or actual is self.MISSING:
                if expected is not actual:
                    return path
            elif expected != actual:
                return path
        return None

    def matches_state(
        self, expected_state: dict[str, Any], operations: list[dict[str, Any]]
    ) -> bool:
        """Quiet predicate used while waiting for live receiver-state convergence."""
        return self.mismatch_path(expected_state, operations) is None

    @staticmethod
    def paths_overlap(first: str, second: str) -> bool:
        """Return whether two JSON Pointer paths refer to overlapping state."""
        return (
            first == second
            or first.startswith(second.rstrip("/") + "/")
            or second.startswith(first.rstrip("/") + "/")
        )

    async def wait_for_update_locked(
        self, expected_state: dict[str, Any], operations: list[dict[str, Any]]
    ) -> None:
        """Wait briefly for a relevant live patch; full snapshot remains authoritative."""
        device = self.device
        paths = [operation["path"] for operation in operations]
        if self.matches_state(expected_state, operations):
            return

        deadline = asyncio.get_running_loop().time() + self.write_convergence_timeout
        while True:
            if self.error:
                return
            relevant_update = any(
                self.paths_overlap(updated, target)
                for updated in self.state_update_paths
                for target in paths
            )
            if relevant_update and self.matches_state(expected_state, operations):
                return

            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                _LOG.warning(
                    "[%s] Timed out waiting for live state convergence; confirming with getmso",
                    device.log_id,
                )
                return

            self.state_update_event.clear()
            try:
                await asyncio.wait_for(
                    self.state_update_event.wait(), timeout=remaining
                )
            except asyncio.TimeoutError:
                _LOG.warning(
                    "[%s] Timed out waiting for live state convergence; confirming with getmso",
                    device.log_id,
                )
                return

    async def execute_locked(
        self,
        operations: list[dict[str, Any]],
        *,
        allow_during_dirac: bool = False,
        refresh_after_update: bool = True,
    ) -> bool:
        """Write and confirm via live updates, with an optional full-state fallback."""
        device = self.device
        if not operations:
            return True
        if device._dirac_commands_blocked() and not allow_during_dirac:
            _LOG.warning("[%s] Rejecting state write while Dirac is applying", device.log_id)
            return False
        if not isinstance(device._state, dict):
            return False

        expected_state = copy.deepcopy(device._state)
        try:
            for operation in operations:
                apply_json_patch(
                    expected_state,
                    operation["op"],
                    operation["path"],
                    operation.get("value"),
                )
        except (KeyError, IndexError, TypeError, ValueError) as err:
            _LOG.error("[%s] Cannot prepare transaction readback: %s", device.log_id, err)
            return False

        payload = json.dumps(operations, separators=(",", ":"))
        self.state_update_paths.clear()
        self.state_update_event.clear()
        self.error = None
        if not await device.send_message(f"changemso {payload}"):
            return False

        await self.wait_for_update_locked(expected_state, operations)
        if self.error:
            _LOG.warning(
                "[%s] Receiver rejected state transaction: %s",
                device.log_id,
                self.error,
            )
            return False
        # Number controls can trust a matching out-of-band patch as confirmation.
        # Keep the full getmso fallback when no matching update arrived.
        if not (
            not refresh_after_update
            and self.matches_state(expected_state, operations)
        ):
            if not await self.refresh_state_locked():
                return False
        if self.error:
            _LOG.warning(
                "[%s] Receiver rejected state transaction: %s",
                device.log_id,
                self.error,
            )
            return False
        mismatch_path = self.mismatch_path(expected_state, operations)
        if mismatch_path is None:
            return True
        if mismatch_path == "<no state>":
            _LOG.error("[%s] Receiver did not apply transaction path: no state returned", device.log_id)
        else:
            expected = self.json_pointer_value(expected_state, mismatch_path)
            actual = self.json_pointer_value(device._state, mismatch_path)
            if expected is self.MISSING or actual is self.MISSING:
                _LOG.error(
                    "[%s] Receiver did not apply transaction path %s",
                    device.log_id,
                    mismatch_path,
                )
            else:
                _LOG.error(
                    "[%s] Receiver state mismatch after transaction at %s",
                    device.log_id,
                    mismatch_path,
                )
        return False
