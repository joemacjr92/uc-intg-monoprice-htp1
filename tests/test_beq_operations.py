"""Focused tests for pure BEQ operation construction and the sub1 routing invariant."""

import json
from pathlib import Path

import pytest

beq = pytest.importorskip("intg_monoprice_htp1.beq")


def make_state():
    slots = []
    for _ in range(16):
        channels = {
            channel: {"Fc": 100, "gaindB": 0, "Q": 1, "FilterType": 0}
            for channel in ("sub1", "sub2", "sub3")
        }
        slots.append({"channels": channels})
    return {
        "peq": {
            "location": "pre",
            "peqsw": False,
            "slots": slots,
        }
    }


def channel_paths(operations):
    return [
        operation["path"]
        for operation in operations
        if "/channels/" in operation.get("path", "")
    ]


def test_load_builder_routes_every_new_filter_to_sub1_only():
    state = make_state()

    operations, error = beq.build_load_beq_ops(
        state,
        "Sub1 routing harness",
        [
            {"type": "PeakingEQ", "freq": 24, "gain": 4.5, "q": 1.1},
            {"type": "LowShelf", "freq": 18, "gain": 2, "q": 0.7},
        ],
    )

    assert error is None
    assert operations is not None
    paths = channel_paths(operations)
    assert paths
    assert all("/channels/sub1/" in path for path in paths)
    assert not any("/channels/sub2/" in path for path in paths)
    assert not any("/channels/sub3/" in path for path in paths)

    new_tag_paths = [
        operation["path"]
        for operation in operations
        if operation.get("op") == "add" and operation.get("path", "").endswith("/beq")
    ]
    assert new_tag_paths == [
        "/peq/slots/0/channels/sub1/beq",
        "/peq/slots/1/channels/sub1/beq",
    ]


def test_sub2_and_sub3_free_slots_cannot_mask_exhausted_sub1():
    state = make_state()
    for slot in state["peq"]["slots"]:
        slot["channels"]["sub1"]["gaindB"] = 3.0
        slot["channels"]["sub2"]["gaindB"] = 0
        slot["channels"]["sub3"]["gaindB"] = 0

    operations, error = beq.build_load_beq_ops(
        state,
        "Must stay on sub1",
        [{"freq": 30, "gain": 2, "q": 1}],
    )

    assert operations is None
    assert error is not None and "sub1" in error


def test_clear_builder_still_cleans_legacy_tags_on_other_channels():
    state = make_state()
    state["peq"]["slots"][4]["channels"]["sub2"].update(
        {"Fc": 42, "gaindB": 3, "Q": 1.2, "FilterType": 0, "beq": True}
    )
    state["peq"]["beqActive"] = "Legacy filter"

    operations = beq.build_clear_beq_ops(state)

    assert operations is not None
    assert {
        operation["path"]
        for operation in operations
        if operation.get("op") == "remove" and operation["path"].endswith("/beq")
    } == {"/peq/slots/4/channels/sub2/beq"}


def test_load_cleans_legacy_tags_but_adds_new_filters_only_to_sub1():
    state = make_state()
    state["peq"]["slots"][4]["channels"]["sub3"].update(
        {"Fc": 42, "gaindB": 3, "Q": 1.2, "FilterType": 0, "beq": True}
    )
    state["peq"]["beqActive"] = "Legacy filter"

    operations, error = beq.build_load_beq_ops(
        state, "Replacement", [{"freq": 28, "gain": 3, "q": 1}]
    )

    assert error is None and operations is not None
    new_tags = [
        operation["path"]
        for operation in operations
        if operation.get("op") == "add" and operation.get("path", "").endswith("/beq")
    ]
    assert new_tags == ["/peq/slots/0/channels/sub1/beq"]
    assert {
        operation["path"]
        for operation in operations
        if operation.get("op") == "remove" and operation["path"].endswith("/beq")
    } == {"/peq/slots/4/channels/sub3/beq"}


@pytest.mark.parametrize("location", ["post", None, "unknown", ""])
def test_load_builder_fails_closed_unless_peq_is_pre(location):
    state = make_state()
    state["peq"]["location"] = location

    operations, error = beq.build_load_beq_ops(
        state, "Wrong placement", [{"freq": 25, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error is not None


def test_filter_normalization_preserves_processor_limits():
    normalized = beq.normalize_beq_filters(
        [{"type": "PeakingEQ", "freq": 1, "gain": 30, "q": 20}]
    )

    assert normalized == [
        {"type": "PeakingEQ", "freq": 10, "gain": 20, "q": 10}
    ]


@pytest.mark.parametrize(
    "filters",
    [
        [],
        [{"type": "NotAFilter", "freq": 20, "gain": 1, "q": 1}],
        [{"type": "PeakingEQ", "freq": float("nan"), "gain": 1, "q": 1}],
        [{"type": "PeakingEQ", "freq": True, "gain": 1, "q": 1}],
    ],
)
def test_filter_normalization_rejects_invalid_payloads(filters):
    assert beq.normalize_beq_filters(filters) is None


def test_malformed_existing_beq_tag_aborts_entire_load_preflight():
    state = make_state()
    state["peq"]["slots"][0]["channels"]["sub1"].update(
        {"gaindB": 2, "beq": True, "Fc": float("nan")}
    )

    operations, error = beq.build_load_beq_ops(
        state, "Do not partially replace", [{"freq": 25, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error == "unable to safely clear existing BEQ filters"


def test_realistic_mso_fixture_keeps_new_beq_operations_on_sub1():
    fixture = Path(__file__).parent / "fixtures" / "mso_beq_pre_active.json"
    state = json.loads(fixture.read_text(encoding="utf-8"))

    operations, error = beq.build_load_beq_ops(
        state,
        "Real MSO sub1 routing harness",
        [{"type": "PeakingEQ", "freq": 31, "gain": 3.5, "q": 1.0}],
    )

    assert error is None and operations is not None
    new_tag_paths = [
        operation["path"]
        for operation in operations
        if operation.get("op") == "add" and operation.get("path", "").endswith("/beq")
    ]
    assert len(new_tag_paths) == 1
    assert new_tag_paths[0].startswith("/peq/slots/")
    assert new_tag_paths[0].endswith("/channels/sub1/beq")
    assert all(
        "/channels/sub1/" in path
        for path in channel_paths(operations)
        if path not in {
            "/peq/slots/0/channels/sub1/Fc",
            "/peq/slots/0/channels/sub1/gaindB",
        }
    )
