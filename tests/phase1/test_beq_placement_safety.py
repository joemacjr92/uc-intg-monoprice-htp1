"""Regression tests for BEQ placement, routing, and browser availability."""

import asyncio
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from intg_monoprice_htp1 import browser
from intg_monoprice_htp1.config import HTP1Config
from intg_monoprice_htp1.device import HTP1Device


BEQ_FIXTURE = Path(__file__).parents[1] / "fixtures" / "mso_beq_pre_active.json"


class RecordingWebSocket:
    def __init__(self):
        self.messages = []

    async def send(self, message):
        self.messages.append(message)


def make_device(location, dirac="on"):
    device = HTP1Device(
        HTP1Config("beq-placement", "BEQ Placement Test", "127.0.0.1"),
        loop=asyncio.get_running_loop(),
    )
    device._is_connected = True
    device._state = json.loads(BEQ_FIXTURE.read_text(encoding="utf-8"))
    device._state["peq"]["location"] = location
    device._state.setdefault("cal", {})["diracactive"] = dirac
    device._state["cal"]["allowBEQ"] = "yes"
    device._state["cal"]["caltoolconnected"] = False
    device._state.setdefault("speakers", {})["groups"] = {
        "sub1": {"present": True},
        "sub2": {"present": True},
        "sub3": {"present": True},
    }
    device._parse_state()
    device._ws = RecordingWebSocket()
    return device


def _capture_transaction(device):
    operations = []

    async def refresh():
        return True

    async def execute(patch):
        operations.append(patch)
        return True

    device._refresh_state_locked = refresh
    device._execute_transaction_locked = execute
    return operations


def _browser_device(location, dirac="off", active="", allow="yes", connected=False):
    return SimpleNamespace(
        name="BEQ Placement Test",
        beq_active=active,
        _state={
            "cal": {
                "diracactive": dirac,
                "allowBEQ": allow,
                "caltoolconnected": connected,
            },
            "peq": {"location": location},
            "speakers": {
                "groups": {
                    "sub1": {"present": True},
                    "sub2": {"present": True},
                    "sub3": {"present": True},
                }
            },
        },
    )


def _browse_options(media_type="root", media_id=None):
    return SimpleNamespace(media_type=media_type, media_id=media_id, paging=None)


def _assert_unavailable_item(result, reason):
    items = result.media.items
    assert len(items) == 1
    item = items[0]
    assert item.title == "BEQ Unavailable"
    assert reason in item.subtitle
    assert item.can_play is False
    assert item.can_browse is False
    assert result.media.can_search is False


def _new_beq_tag_paths(operations):
    return {
        operation["path"]
        for operation in operations
        if operation.get("op") == "add" and operation.get("path", "").endswith("/beq")
    }


def test_beq_load_in_pre_placement_never_writes_peq_location():
    async def exercise():
        device = make_device("pre", dirac="on")
        device._state["peq"]["allowPEQLocationChange"] = "no"
        captured = _capture_transaction(device)
        assert await device.load_beq(
            "Pre placement test",
            [{"type": "PeakingEQ", "freq": 25, "gain": 3.5, "q": 1.2}],
        )

        assert len(captured) == 1
        operations = captured[0]
        assert not any(operation.get("path") == "/peq/location" for operation in operations)
        assert device._state["peq"]["allowPEQLocationChange"] == "no"
        assert _new_beq_tag_paths(operations) == {"/peq/slots/0/channels/sub1/beq"}
        assert device._get_sub_channels() == ["sub1"]

    asyncio.run(exercise())


@pytest.mark.parametrize("dirac", ["off", "bypass"])
def test_beq_load_in_post_placement_targets_all_present_subwoofers(dirac):
    async def exercise():
        device = make_device("post", dirac=dirac)
        captured = _capture_transaction(device)
        assert await device.load_beq(
            "Post placement test",
            [{"type": "PeakingEQ", "freq": 25, "gain": 3.5, "q": 1.2}],
        )

        assert len(captured) == 1
        assert _new_beq_tag_paths(captured[0]) == {
            "/peq/slots/0/channels/sub1/beq",
            "/peq/slots/0/channels/sub2/beq",
            "/peq/slots/0/channels/sub3/beq",
        }
        assert device._get_sub_channels() == ["sub1", "sub2", "sub3"]

    asyncio.run(exercise())


def test_beq_load_in_post_placement_is_rejected_while_dirac_is_on():
    async def exercise():
        device = make_device("post", dirac="on")
        captured = _capture_transaction(device)
        assert not await device.load_beq(
            "Post placement test",
            [{"type": "PeakingEQ", "freq": 25, "gain": 3.5, "q": 1.2}],
        )
        assert captured == []

    asyncio.run(exercise())


def test_beq_load_with_insufficient_capacity_on_one_post_channel_sends_no_write():
    async def exercise():
        device = make_device("post", dirac="off")
        for slot in device._state["peq"]["slots"]:
            slot["channels"]["sub2"].update(
                {"Fc": 40, "gaindB": 2, "Q": 1, "FilterType": 0}
            )
        captured = _capture_transaction(device)
        assert not await device.load_beq(
            "Post capacity test",
            [{"type": "PeakingEQ", "freq": 25, "gain": 3.5, "q": 1.2}],
        )
        assert captured == []

    asyncio.run(exercise())


@pytest.mark.parametrize(
    ("permission", "connected"),
    [("no", False), ("yes", True)],
)
def test_beq_load_receiver_safety_gates_send_no_write(permission, connected):
    async def exercise():
        device = make_device("pre", dirac="on")
        device._state["cal"]["allowBEQ"] = permission
        device._state["cal"]["caltoolconnected"] = connected
        captured = _capture_transaction(device)
        assert not await device.load_beq(
            "Receiver gate test",
            [{"type": "PeakingEQ", "freq": 25, "gain": 3.5, "q": 1.2}],
        )
        assert captured == []

    asyncio.run(exercise())


@pytest.mark.parametrize("location", [None, "unknown", ""])
def test_beq_load_with_unknown_placement_fails_closed_without_write(location):
    async def exercise():
        device = make_device(location)
        captured = _capture_transaction(device)
        assert not await device.load_beq(
            "Unknown placement test",
            [{"type": "PeakingEQ", "freq": 25, "gain": 3.5, "q": 1.2}],
        )
        assert captured == []

    asyncio.run(exercise())


def test_beq_root_browse_shows_catalogue_when_peq_is_pre():
    async def exercise():
        result = await browser.browse(
            _browser_device("pre", dirac="on"), _browse_options()
        )
        assert [item.title for item in result.media.items] == ["BEQ Catalogue"]
        assert result.media.items[0].can_browse is True

    asyncio.run(exercise())


def test_beq_root_browse_shows_catalogue_for_post_when_dirac_is_off():
    async def exercise():
        result = await browser.browse(
            _browser_device("post", dirac="off"), _browse_options()
        )
        assert [item.title for item in result.media.items] == ["BEQ Catalogue"]
        assert result.media.items[0].can_browse is True

    asyncio.run(exercise())


@pytest.mark.parametrize(
    ("device", "reason"),
    [
        (_browser_device("post", dirac="on"), "Dirac Off or Bypass"),
        (_browser_device("post", dirac="unknown"), "Dirac Off or Bypass"),
        (_browser_device("post", dirac="off", allow="no"), "allowBEQ"),
        (_browser_device("pre", allow="no"), "allowBEQ"),
        (_browser_device("pre", connected=True), "calibration tool"),
        (_browser_device("unknown"), "PEQ placement"),
    ],
)
def test_beq_browser_hides_catalogue_when_receiver_state_is_ineligible(
    monkeypatch, device, reason
):
    async def exercise():
        async def index_must_not_load():
            raise AssertionError("BEQ catalogue must not load while receiver state is ineligible")

        monkeypatch.setattr(browser, "_load_index", index_must_not_load)
        result = await browser.browse(device, _browse_options())
        _assert_unavailable_item(result, reason)

    asyncio.run(exercise())


def test_unavailable_beq_browser_keeps_existing_clear_action_available(monkeypatch):
    async def exercise():
        async def index_must_not_load():
            raise AssertionError("BEQ catalogue must not load while receiver state is ineligible")

        monkeypatch.setattr(browser, "_load_index", index_must_not_load)
        result = await browser.browse(
            _browser_device("post", dirac="on", active="Previously loaded BEQ"),
            _browse_options(),
        )

        assert [item.title for item in result.media.items] == [
            "BEQ Unavailable",
            "Clear BEQ: Previously loaded BEQ",
        ]
        assert result.media.items[0].can_play is False
        assert result.media.items[1].can_play is True
        assert result.media.can_search is False

    asyncio.run(exercise())


def test_beq_root_browse_keeps_clear_action_available_when_eligible():
    async def exercise():
        result = await browser.browse(
            _browser_device("post", dirac="bypass", active="Currently loaded BEQ"),
            _browse_options(),
        )
        assert [item.title for item in result.media.items] == [
            "BEQ Catalogue",
            "Clear BEQ: Currently loaded BEQ",
        ]
        assert result.media.items[0].can_browse is True
        assert result.media.items[1].can_play is True

    asyncio.run(exercise())


@pytest.mark.parametrize(
    ("location", "dirac", "allow", "connected", "blocked"),
    [
        ("post", "on", "yes", False, True),
        ("post", "off", "no", False, True),
        ("pre", "on", "yes", True, True),
        ("post", "off", "yes", False, False),
        ("post", "bypass", "yes", False, False),
        ("pre", "on", "yes", False, False),
    ],
)
def test_beq_search_obeys_same_receiver_eligibility_gates(
    monkeypatch, location, dirac, allow, connected, blocked
):
    async def exercise():
        browser._index = {
            "entries": [{
                "id": "0123456789abcdef",
                "title": "Example Film",
                "author": "Example Author",
                "year": "2026",
                "audioTypes": [],
            }],
            "categories": {"film": [0]},
        }
        browser._manifest = {"version": "0123456789abcdef"}
        browser._index_loaded_at = time.monotonic()

        result = await browser.search(
            _browser_device(location, dirac, allow=allow, connected=connected),
            SimpleNamespace(query="example", paging=None),
        )
        if blocked:
            assert result.media == []
            assert result.pagination.count == 0
        else:
            assert [item.title for item in result.media] == ["Example Film Example Author"]
            assert result.pagination.count == 1

    asyncio.run(exercise())
