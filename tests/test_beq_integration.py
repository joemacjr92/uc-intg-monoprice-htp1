"""BEQ browser, command dispatch, and device transaction integration tests."""

import asyncio
from types import SimpleNamespace

import pytest

from intg_monoprice_htp1 import browser
from intg_monoprice_htp1.config import HTP1Config
from intg_monoprice_htp1.device import HTP1Device
from intg_monoprice_htp1.media_player import HTP1MediaPlayer
from ucapi import StatusCodes


def make_state(location="pre", dirac="off", present=("sub1", "sub2", "sub3")):
    channels = {
        name: {"Fc": 100, "gaindB": 0, "Q": 1, "FilterType": 0}
        for name in ("sub1", "sub2", "sub3", "sub4")
    }
    return {
        "cal": {
            "allowBEQ": "yes",
            "caltoolconnected": False,
            "diracactive": dirac,
        },
        "peq": {
            "location": location,
            "peqsw": False,
            "slots": [{"channels": dict(channels)} for _ in range(16)],
        },
        "speakers": {
            "groups": {
                name: {"present": name in present}
                for name in ("sub1", "sub2", "sub3", "sub4")
            }
        },
    }


def options(media_type="root", query="film"):
    return SimpleNamespace(
        media_type=media_type,
        media_id="",
        query=query,
        paging=SimpleNamespace(page=1, limit=50),
    )


@pytest.mark.parametrize(
    ("state", "expected_reason"),
    [
        (None, "receiver state is unavailable"),
        (make_state(location="post", dirac="on"), "Post PEQ requires Dirac"),
        (make_state(location="post", dirac="unknown"), "Post PEQ requires Dirac"),
        (make_state(location="unknown"), "unknown PEQ placement"),
        (
            {
                **make_state(),
                "cal": {"allowBEQ": "no", "caltoolconnected": False, "diracactive": "off"},
            },
            "BEQ is disabled",
        ),
        (
            {
                **make_state(),
                "cal": {"allowBEQ": "yes", "caltoolconnected": True, "diracactive": "off"},
            },
            "calibration tool is connected",
        ),
    ],
)
def test_browse_explains_unavailable_beq_and_keeps_clear_action(state, expected_reason):
    device = SimpleNamespace(_state=state, beq_active="Existing BEQ", name="HTP-1")

    result = asyncio.run(browser.browse(device, options()))

    assert result.media.items[0].media_type == "beq_unavailable"
    assert expected_reason in result.media.items[0].subtitle
    assert result.media.items[1].media_type == "beq_clear"
    assert result.media.items[1].media_id == "beq:clear"
    assert result.media.items[1].can_play is True


@pytest.mark.parametrize(
    ("location", "dirac"),
    [("pre", "on"), ("post", "off"), ("post", "bypass")],
)
def test_browse_allows_only_supported_pre_and_post_states(monkeypatch, location, dirac):
    device = SimpleNamespace(
        _state=make_state(location=location, dirac=dirac),
        beq_active="",
        name="HTP-1",
    )
    expected = object()
    monkeypatch.setattr(browser, "_browse_root", lambda actual: expected)

    result = asyncio.run(browser.browse(device, options()))

    assert result is expected


def test_search_returns_empty_results_when_beq_is_unavailable(monkeypatch):
    device = SimpleNamespace(_state=make_state(location="post", dirac="on"))

    async def unexpected_index_load():
        raise AssertionError("catalogue should not be fetched when BEQ is unavailable")

    monkeypatch.setattr(browser, "_load_index", unexpected_index_load)
    result = asyncio.run(browser.search(device, options(query="film")))

    assert result.media == []
    assert result.pagination.count == 0


def test_search_uses_catalogue_when_beq_is_eligible(monkeypatch):
    device = SimpleNamespace(_state=make_state(location="post", dirac="bypass"))
    monkeypatch.setattr(
        browser,
        "_index",
        {
            "entries": [
                {
                    "id": "0123456789abcdef",
                    "title": "Example Film",
                    "author": "Studio",
                    "year": "2026",
                    "audioTypes": ["Atmos"],
                }
            ]
        },
    )

    async def load_index():
        return True

    monkeypatch.setattr(browser, "_load_index", load_index)
    result = asyncio.run(browser.search(device, options(query="example")))

    assert len(result.media) == 1
    assert result.media[0].media_id == "beq:0123456789abcdef"


@pytest.mark.asyncio
async def test_device_load_refreshes_state_and_updates_active_title_only_after_success(monkeypatch):
    device = HTP1Device(
        HTP1Config("test", "Test HTP-1", "127.0.0.1"),
        loop=asyncio.get_running_loop(),
    )
    device._state = make_state(location="post", dirac="off")
    device.beq_active = "Previous"
    refresh_calls = []
    sent_operations = []

    async def refresh():
        refresh_calls.append(True)
        return True

    async def execute(operations):
        sent_operations.extend(operations)
        return True

    monkeypatch.setattr(device, "_dirac_commands_blocked", lambda: False)
    monkeypatch.setattr(device, "_refresh_state_locked", refresh)
    monkeypatch.setattr(device, "_execute_transaction_locked", execute)

    result = await device.load_beq("New BEQ", [{"freq": 31, "gain": 3, "q": 1}])

    assert result is True
    assert refresh_calls == [True]
    assert device.beq_active == "New BEQ"
    assert {
        operation["path"]
        for operation in sent_operations
        if operation.get("op") == "add" and operation["path"].endswith("/beq")
    } == {
        "/peq/slots/0/channels/sub1/beq",
        "/peq/slots/0/channels/sub2/beq",
        "/peq/slots/0/channels/sub3/beq",
    }


@pytest.mark.asyncio
async def test_device_does_not_write_when_fresh_state_refresh_fails(monkeypatch):
    device = HTP1Device(
        HTP1Config("test", "Test HTP-1", "127.0.0.1"),
        loop=asyncio.get_running_loop(),
    )
    device._state = make_state()
    execute_calls = []

    async def refresh():
        return False

    async def execute(operations):
        execute_calls.append(operations)
        return True

    monkeypatch.setattr(device, "_dirac_commands_blocked", lambda: False)
    monkeypatch.setattr(device, "_refresh_state_locked", refresh)
    monkeypatch.setattr(device, "_execute_transaction_locked", execute)

    assert await device.load_beq("Must not load", [{"freq": 31, "gain": 3, "q": 1}]) is False
    assert execute_calls == []


@pytest.mark.asyncio
async def test_device_does_not_refresh_or_write_while_dirac_operation_blocks_commands(monkeypatch):
    device = HTP1Device(
        HTP1Config("test", "Test HTP-1", "127.0.0.1"),
        loop=asyncio.get_running_loop(),
    )
    refresh_calls = []

    async def refresh():
        refresh_calls.append(True)
        return True

    monkeypatch.setattr(device, "_dirac_commands_blocked", lambda: True)
    monkeypatch.setattr(device, "_refresh_state_locked", refresh)

    assert await device.load_beq("Blocked", [{"freq": 31, "gain": 3, "q": 1}]) is False
    assert refresh_calls == []


@pytest.mark.asyncio
async def test_device_does_not_change_active_title_when_transaction_fails(monkeypatch):
    device = HTP1Device(
        HTP1Config("test", "Test HTP-1", "127.0.0.1"),
        loop=asyncio.get_running_loop(),
    )
    device._state = make_state()
    device.beq_active = "Previous"

    async def refresh():
        return True

    async def execute(operations):
        return False

    monkeypatch.setattr(device, "_dirac_commands_blocked", lambda: False)
    monkeypatch.setattr(device, "_refresh_state_locked", refresh)
    monkeypatch.setattr(device, "_execute_transaction_locked", execute)

    assert await device.load_beq("Failed replacement", [{"freq": 31, "gain": 3, "q": 1}]) is False
    assert device.beq_active == "Previous"


@pytest.mark.asyncio
async def test_media_player_clear_dispatch_returns_receiver_result():
    async def clear_beq():
        return True

    device = SimpleNamespace(clear_beq=clear_beq)
    player = object.__new__(HTP1MediaPlayer)
    player._device = device

    result = await player._handle_play_media({"media_id": "beq:clear"})

    assert result == StatusCodes.OK


@pytest.mark.asyncio
async def test_media_player_rejects_malformed_and_unknown_media_ids():
    player = object.__new__(HTP1MediaPlayer)
    player._device = SimpleNamespace()

    assert await player._handle_play_media(None) == StatusCodes.BAD_REQUEST
    assert await player._handle_play_media({"media_id": ""}) == StatusCodes.BAD_REQUEST
    assert await player._handle_play_media({"media_id": "not-beq"}) == StatusCodes.NOT_IMPLEMENTED
