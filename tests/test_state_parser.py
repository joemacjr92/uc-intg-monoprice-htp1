import copy

import pytest

state_parser = pytest.importorskip("intg_monoprice_htp1.state_parser")
parse_state = state_parser.parse_state


def receiver_state():
    return {
        "powerIsOn": True,
        "muted": False,
        "volume": -27,
        "input": "h1",
        "inputs": {
            "h1": {"label": "Movies", "visible": True},
            "h2": {"label": "Streaming", "visible": True},
            "h3": {"label": "Hidden", "visible": False},
            "h4": {"label": "Player-owned", "visible": True, "addon": True},
            "h5": {"visible": True},
            "h6": "malformed",
        },
        "upmix": {"select": "native"},
        "status": {
            "DECSourceProgram": "PCM",
            "DECProgramFormat": "2.0.0",
            "SurroundMode": "Direct",
            "ENCListeningFormat": "2.3.0",
        },
        "videostat": {
            "VideoResolution": "3840x2160",
            "HDRstatus": "HDR10",
            "VideoColorSpace": "BT.2020",
            "VideoMode": "2160p",
            "VideoBitDepth": "10-bit",
        },
        "cal": {
            "zeroPoint": -7,
            "vpl": -80,
            "vph": -14,
            "diracactive": "on",
            "currentdiracslot": 1,
            "slots": [
                {"valid": True, "name": "Reference"},
                {"valid": True, "name": "Movie"},
                {"valid": False, "name": "Invalid"},
                {"valid": True, "name": "Movie"},
                {"valid": True, "name": ""},
            ],
        },
        "peq": {"peqsw": True, "beqActive": "Example BEQ"},
        "loudness": "on",
        "night": True,
        "shaker": {
            "mute": "off",
            "activePreset": 2,
            "trim": -4,
            "presets": {"2": {"trim": -2}},
        },
    }


def test_parses_realistic_receiver_snapshot_without_mutating_it():
    state = receiver_state()
    original = copy.deepcopy(state)

    parsed = parse_state(
        state,
        dirac_status_text="Movie",
        is_connected=True,
    )

    assert parsed is not None
    assert parsed.power is True
    assert parsed.muted is False
    assert parsed.volume_db == -20
    assert parsed.zp == -7
    assert parsed.vpl == -80
    assert parsed.vph == -14
    assert parsed.current_source == "Movies"
    assert parsed.source_list == ["Movies", "Streaming"]
    assert parsed.ss_mute == "off"
    assert parsed.ss_preset == 3
    # Applied top-level trim wins over the saved preset trim.
    assert parsed.ss_trim == -4
    assert parsed.audio_format == "2.0.0 PCM"
    assert parsed.output_audio_format == "2.3.0 Direct"
    assert parsed.surround_mode == "native"
    assert parsed.sound_mode_display == "NATIVE"
    assert parsed.slot_names == ["Reference", "Movie", "Movie"]
    assert parsed.slot_index == {"Reference": 0, "Movie": 1}
    assert parsed.dirac_slot_name == "Movie"
    assert parsed.video_mode == "3840x2160 HDR10 BT.2020 2160p 10-bit"
    assert parsed.beq_active == "Example BEQ"
    assert parsed.sensor_data == {
        "input": "Movies",
        "volume": "-20",
        "mute": "Off",
        "ss_trim": "-4",
        "ss_mute": "Off",
        "ss_preset": 3,
        "loudness": "On",
        "night_mode": "On",
        "peq": "On",
        "sound_mode": "NATIVE",
        "audio_format": "2.0.0 PCM",
        "output_audio_format": "2.3.0 Direct",
        "dirac_slot": "Movie",
        "video_mode": "3840x2160 HDR10 BT.2020 2160p 10-bit",
        "connection": "Connected",
        "beq_active": "Example BEQ",
    }
    assert state == original


def test_dirac_sensor_retains_lifecycle_status_separately_from_slot_name():
    parsed = parse_state(
        receiver_state(),
        dirac_status_text="6 Point Directional",
    )

    assert parsed.dirac_slot_name == "Movie"
    assert parsed.sensor_data["dirac_slot"] == "6 Point Directional"


def test_dirac_display_hold_preserves_last_confirmed_name():
    parsed = parse_state(
        receiver_state(),
        dirac_display_held=True,
        current_dirac_slot_name="Previously confirmed",
        dirac_status_text="Loading Movie",
    )

    assert parsed is not None
    assert parsed.dirac_slot_name == "Previously confirmed"
    assert parsed.sensor_data["dirac_slot"] == "Loading Movie"


def test_dirac_modes_and_invalid_slot_index_keep_existing_display_rules():
    state = receiver_state()

    state["cal"]["diracactive"] = "bypass"
    parsed = parse_state(state)
    assert parsed.dirac_slot_name == "Dirac Bypass"

    state["cal"]["diracactive"] = "off"
    parsed = parse_state(state)
    assert parsed.dirac_slot_name == "Dirac Off"

    state["cal"]["diracactive"] = "on"
    state["cal"]["currentdiracslot"] = 99
    parsed = parse_state(state)
    assert parsed.dirac_slot_name == "Dirac Off"


def test_malformed_sections_use_safe_defaults_and_reject_boolean_numbers():
    parsed = parse_state(
        {
            "powerIsOn": "yes",
            "muted": 1,
            "volume": float("inf"),
            "cal": [],
            "shaker": [],
            "inputs": [],
            "status": [],
            "upmix": [],
            "videostat": [],
            "peq": [],
            "loudness": True,
            "night": "off",
        }
    )

    assert parsed is not None
    assert parsed.power is False
    assert parsed.muted is False
    assert parsed.volume_db == 0
    assert parsed.zp == 0
    assert parsed.vpl == -80
    assert parsed.vph == 12
    assert parsed.ss_mute == "off"
    assert parsed.ss_preset == 0
    assert parsed.ss_trim == 0
    assert parsed.current_source == ""
    assert parsed.source_list == []
    assert parsed.slot_names == []
    assert parsed.slot_index == {}
    assert parsed.dirac_slot_name == "Dirac Off"
    assert parsed.audio_format == "none"
    assert parsed.output_audio_format == ""
    assert parsed.sound_mode_display == ""
    assert parsed.video_mode == "-----"
    assert parsed.beq_active == ""
    assert parsed.sensor_data["loudness"] == "On"
    assert parsed.sensor_data["night_mode"] == "Off"
    assert parsed.sensor_data["peq"] == "Off"
    assert parsed.sensor_data["beq_active"] == "None"


def test_empty_or_non_dictionary_snapshot_is_not_parsed():
    assert parse_state({}) is None
    assert parse_state(None) is None
    assert parse_state([]) is None


def test_unknown_sound_mode_is_preserved_as_its_display_value():
    state = receiver_state()
    state["upmix"]["select"] = "future-mode"

    parsed = parse_state(state)

    assert parsed.sound_mode_display == "future-mode"
