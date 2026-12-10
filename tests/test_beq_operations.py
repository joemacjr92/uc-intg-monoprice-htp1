"""Fast, hardware-free tests for BEQ eligibility, routing, and PEQ safety."""

import json
from pathlib import Path

import pytest

from intg_monoprice_htp1 import beq


def make_state(location="pre", dirac="off", subwoofer_channels=("sub1", "sub2", "sub3")):
    slots = []
    for _ in range(16):
        channels = {
            channel: {"Fc": 100, "gaindB": 0, "Q": 1, "FilterType": 0}
            for channel in ("sub1", "sub2", "sub3", "sub4")
        }
        slots.append({"channels": channels})
    return {
        "cal": {
            "allowBEQ": "yes",
            "caltoolconnected": False,
            "diracactive": dirac,
        },
        "peq": {"location": location, "peqsw": False, "slots": slots},
        "speakers": {
            "groups": {
                channel: {"present": channel in subwoofer_channels}
                for channel in ("sub1", "sub2", "sub3", "sub4")
            }
        },
    }


def channel_paths(operations):
    return [
        operation["path"]
        for operation in operations
        if "/channels/" in operation.get("path", "")
    ]


def new_beq_tag_paths(operations):
    return [
        operation["path"]
        for operation in operations
        if operation.get("op") == "add" and operation.get("path", "").endswith("/beq")
    ]


def test_pre_placement_targets_sub1_only_even_when_dirac_is_on():
    state = make_state(location="pre", dirac="on")

    operations, error = beq.build_load_beq_ops(
        state, "Pre routing", [{"freq": 24, "gain": 4.5, "q": 1.1}]
    )

    assert error is None and operations is not None
    assert new_beq_tag_paths(operations) == ["/peq/slots/0/channels/sub1/beq"]
    assert all("/channels/sub1/" in path for path in channel_paths(operations))


@pytest.mark.parametrize("dirac", ["off", "bypass"])
def test_post_placement_targets_every_present_subwoofer(dirac):
    state = make_state(location="post", dirac=dirac)

    operations, error = beq.build_load_beq_ops(
        state, "Post routing", [{"freq": 24, "gain": 4.5, "q": 1.1}]
    )

    assert error is None and operations is not None
    assert set(new_beq_tag_paths(operations)) == {
        "/peq/slots/0/channels/sub1/beq",
        "/peq/slots/0/channels/sub2/beq",
        "/peq/slots/0/channels/sub3/beq",
    }


def test_post_placement_ignores_subwoofer_outputs_not_present():
    state = make_state(location="post", dirac="off", subwoofer_channels=("sub1", "sub3"))

    operations, error = beq.build_load_beq_ops(
        state, "Present outputs only", [{"freq": 24, "gain": 4.5, "q": 1.1}]
    )

    assert error is None and operations is not None
    assert set(new_beq_tag_paths(operations)) == {
        "/peq/slots/0/channels/sub1/beq",
        "/peq/slots/0/channels/sub3/beq",
    }


@pytest.mark.parametrize("dirac", ["on", "unknown", None, ""])
def test_post_placement_fails_closed_unless_dirac_is_off_or_bypassed(dirac):
    state = make_state(location="post", dirac=dirac)

    operations, error = beq.build_load_beq_ops(
        state, "Dirac safety", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error and "Dirac" in error


@pytest.mark.parametrize("location", [None, "unknown", "", "pre-dirac"])
def test_unknown_peq_placement_fails_closed(location):
    state = make_state(location=location)

    operations, error = beq.build_load_beq_ops(
        state, "Unknown placement", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error and "placement" in error


def test_pre_placement_does_not_require_dirac_to_be_off():
    state = make_state(location="pre", dirac="on")

    channels, error = beq.resolve_beq_channels(state)

    assert error is None
    assert channels == ["sub1"]


def test_post_placement_requires_at_least_one_present_subwoofer():
    state = make_state(location="post", dirac="off", subwoofer_channels=())

    channels, error = beq.resolve_beq_channels(state)

    assert channels is None
    assert error == "Post PEQ has no configured subwoofer outputs"


@pytest.mark.parametrize("permission", ["no", "false", False, None, "", "unexpected"])
def test_receiver_beq_permission_denial_fails_before_any_operations(permission):
    state = make_state()
    state["cal"]["allowBEQ"] = permission

    operations, error = beq.build_load_beq_ops(
        state, "Permission denied", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error and "allowBEQ" in error


def test_missing_receiver_beq_permission_remains_compatible():
    state = make_state()
    del state["cal"]["allowBEQ"]

    operations, error = beq.build_load_beq_ops(
        state, "Missing permission field", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert error is None and operations is not None


def test_connected_dirac_calibration_tool_blocks_beq():
    state = make_state()
    state["cal"]["caltoolconnected"] = True

    operations, error = beq.build_load_beq_ops(
        state, "Calibration active", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error and "calibration tool" in error


@pytest.mark.parametrize("connection_state", [None, "true", 1])
def test_unknown_calibration_tool_state_fails_closed(connection_state):
    state = make_state()
    state["cal"]["caltoolconnected"] = connection_state

    operations, error = beq.build_load_beq_ops(
        state, "Unknown calibration state", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error and "state is unknown" in error


def test_zero_gain_non_neutral_user_filter_is_never_reused():
    state = make_state()
    state["peq"]["slots"][0]["channels"]["sub1"].update(
        {"Fc": 35, "gaindB": 0, "Q": 1.2, "FilterType": 0}
    )

    assert beq.find_empty_peq_slot(state, 0, "sub1") == 1

    operations, error = beq.build_load_beq_ops(
        state, "Preserve zero-gain user filter", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert error is None and operations is not None
    assert "/peq/slots/0/channels/sub1/Fc" not in {
        operation["path"] for operation in operations
    }
    assert "/peq/slots/1/channels/sub1/beq" in new_beq_tag_paths(operations)


@pytest.mark.parametrize(
    "field,value",
    [("Fc", 101), ("Q", 1.1), ("FilterType", 1)],
)
def test_any_non_neutral_coefficient_protects_an_untagged_band(field, value):
    state = make_state()
    state["peq"]["slots"][0]["channels"]["sub1"][field] = value

    assert beq.find_empty_peq_slot(state, 0, "sub1") == 1


def test_exact_neutral_tuple_is_available():
    state = make_state()

    assert beq.find_empty_peq_slot(state, 0, "sub1") == 0


def test_tagged_beq_band_is_reusable_even_when_not_neutral():
    state = make_state()
    state["peq"]["slots"][0]["channels"]["sub1"].update(
        {"Fc": 31, "gaindB": -2.5, "Q": 2.1, "FilterType": 0, "beq": True}
    )

    assert beq.find_empty_peq_slot(state, 0, "sub1") == 0


def test_post_channels_allocate_independently_and_preserve_user_filters():
    state = make_state(location="post", dirac="off")
    state["peq"]["slots"][0]["channels"]["sub2"].update(
        {"Fc": 40, "gaindB": 0, "Q": 1.5, "FilterType": 0}
    )
    state["peq"]["slots"][0]["channels"]["sub3"].update(
        {"Fc": 55, "gaindB": 2, "Q": 1, "FilterType": 0}
    )

    operations, error = beq.build_load_beq_ops(
        state, "Independent allocation", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert error is None and operations is not None
    assert set(new_beq_tag_paths(operations)) == {
        "/peq/slots/0/channels/sub1/beq",
        "/peq/slots/1/channels/sub2/beq",
        "/peq/slots/1/channels/sub3/beq",
    }
    paths = {operation["path"] for operation in operations}
    assert "/peq/slots/0/channels/sub2/Fc" not in paths
    assert "/peq/slots/0/channels/sub3/Fc" not in paths


def test_insufficient_capacity_on_one_post_channel_aborts_entire_preflight():
    state = make_state(location="post", dirac="off")
    for slot in state["peq"]["slots"]:
        slot["channels"]["sub2"].update(
            {"Fc": 40, "gaindB": 2, "Q": 1, "FilterType": 0}
        )

    operations, error = beq.build_load_beq_ops(
        state, "No partial Post write", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error and "sub2" in error


def test_load_cleans_legacy_tags_but_writes_only_current_target_channels():
    state = make_state(location="pre")
    state["peq"]["slots"][4]["channels"]["sub3"].update(
        {"Fc": 42, "gaindB": 3, "Q": 1.2, "FilterType": 0, "beq": True}
    )
    state["peq"]["beqActive"] = "Legacy filter"

    operations, error = beq.build_load_beq_ops(
        state, "Replacement", [{"freq": 28, "gain": 3, "q": 1}]
    )

    assert error is None and operations is not None
    assert new_beq_tag_paths(operations) == ["/peq/slots/0/channels/sub1/beq"]
    assert "/peq/slots/4/channels/sub3/beq" in {
        operation["path"]
        for operation in operations
        if operation.get("op") == "remove"
    }


def test_clear_only_resets_beq_tagged_bands_and_preserves_user_peq():
    state = make_state()
    user_filter = {"Fc": 42, "gaindB": 0, "Q": 1.4, "FilterType": 0}
    state["peq"]["slots"][0]["channels"]["sub1"].update(
        {"Fc": 31, "gaindB": 2, "Q": 1, "FilterType": 0, "beq": True}
    )
    state["peq"]["slots"][1]["channels"]["sub1"].update(user_filter)
    state["peq"]["beqActive"] = "Existing BEQ"

    operations = beq.build_clear_beq_ops(state)

    assert operations is not None
    paths = {operation["path"] for operation in operations}
    assert "/peq/slots/0/channels/sub1/Fc" in paths
    assert "/peq/slots/1/channels/sub1/Fc" not in paths
    assert "/peq/slots/0/channels/sub1/beq" in paths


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


def test_filter_normalization_preserves_processor_limits():
    normalized = beq.normalize_beq_filters(
        [{"type": "PeakingEQ", "freq": 1, "gain": 30, "q": 20}]
    )

    assert normalized == [{"type": "PeakingEQ", "freq": 10, "gain": 20, "q": 10}]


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


def test_realistic_mso_fixture_keeps_pre_beq_operations_on_sub1():
    fixture = Path(__file__).parent / "fixtures" / "mso_beq_pre_active.json"
    state = json.loads(fixture.read_text(encoding="utf-8"))

    operations, error = beq.build_load_beq_ops(
        state,
        "Real MSO sub1 routing harness",
        [{"type": "PeakingEQ", "freq": 31, "gain": 3.5, "q": 1.0}],
    )

    assert error is None and operations is not None
    assert len(new_beq_tag_paths(operations)) == 1
    assert new_beq_tag_paths(operations)[0].endswith("/channels/sub1/beq")
    assert all("/channels/sub1/" in path for path in channel_paths(operations))


def test_bypassed_neutral_band_is_not_reused():
    state = make_state()
    state["peq"]["slots"][0]["channels"]["sub1"]["bypass"] = True

    assert beq.find_empty_peq_slot(state, 0, "sub1") == 1

    operations, error = beq.build_load_beq_ops(
        state, "Skip bypassed neutral band", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert error is None and operations is not None
    assert new_beq_tag_paths(operations) == ["/peq/slots/1/channels/sub1/beq"]


def test_bypassed_tagged_beq_band_is_not_reused():
    state = make_state()
    state["peq"]["slots"][0]["channels"]["sub1"].update(
        {"Fc": 31, "gaindB": 2, "Q": 1, "FilterType": 0, "beq": True, "bypass": True}
    )

    assert beq.find_empty_peq_slot(state, 0, "sub1") == 1

    operations, error = beq.build_load_beq_ops(
        state, "Skip bypassed tagged band", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert error is None and operations is not None
    assert new_beq_tag_paths(operations) == ["/peq/slots/1/channels/sub1/beq"]


def test_bypassed_bands_do_not_count_toward_beq_capacity():
    state = make_state()
    for slot in state["peq"]["slots"]:
        slot["channels"]["sub1"]["bypass"] = True

    operations, error = beq.build_load_beq_ops(
        state, "No active PEQ slots", [{"freq": 24, "gain": 2, "q": 1}]
    )

    assert operations is None
    assert error and "sub1" in error
