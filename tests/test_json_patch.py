import pytest

try:
    from intg_monoprice_htp1.json_patch import apply_json_patch
except ModuleNotFoundError as err:
    if err.name != "intg_monoprice_htp1.json_patch":
        raise
    from intg_monoprice_htp1.device import apply_json_patch


def test_dictionary_add_replace_and_remove_with_json_pointer_escaping():
    state = {"a/b": {"tilde~key": 1}}

    apply_json_patch(state, "add", "/a~1b/new", 2)
    apply_json_patch(state, "add", "/a~1b/tilde~0key", 3)
    apply_json_patch(state, "replace", "/a~1b/new", 4)
    apply_json_patch(state, "remove", "/a~1b/new")

    assert state == {"a/b": {"tilde~key": 3}}


def test_array_add_inserts_replace_overwrites_and_remove_deletes():
    state = {"items": ["first", "third"]}

    apply_json_patch(state, "add", "/items/1", "second")
    apply_json_patch(state, "replace", "/items/0", "zero")
    apply_json_patch(state, "add", "/items/-", "last")
    apply_json_patch(state, "remove", "/items/2")

    assert state == {"items": ["zero", "second", "last"]}


def test_patch_can_add_nested_dictionary_members():
    state = {"parent": {}}

    apply_json_patch(state, "add", "/parent/child", {"enabled": True})

    assert state == {"parent": {"child": {"enabled": True}}}


@pytest.mark.parametrize(
    ("operation", "path", "value", "error"),
    [
        ("move", "/value", 1, ValueError),
        ("copy", "/value", 1, ValueError),
        ("replace", "value", 1, ValueError),
        ("replace", "/missing", 1, KeyError),
        ("remove", "/items/4", None, IndexError),
        ("add", "/items/4", 1, IndexError),
        ("replace", "/items/-", 1, ValueError),
        ("replace", "/items/not-an-index", 1, ValueError),
        ("replace", "/bad~2escape", 1, ValueError),
    ],
)
def test_invalid_patch_operations_and_paths_are_rejected(operation, path, value, error):
    state = {"value": 1, "items": [1, 2]}

    with pytest.raises(error):
        apply_json_patch(state, operation, path, value)


def test_patch_rejects_scalar_intermediate_nodes():
    with pytest.raises(TypeError):
        apply_json_patch({"scalar": 1}, "replace", "/scalar/child", 2)


def test_failed_patch_does_not_mutate_state():
    state = {"items": [1, 2], "value": 3}
    original = {"items": [1, 2], "value": 3}

    with pytest.raises(IndexError):
        apply_json_patch(state, "add", "/items/5", 4)

    assert state == original



def test_remove_of_missing_dictionary_member_is_a_no_op():
    state = {"present": 1}

    apply_json_patch(state, "remove", "/missing")

    assert state == {"present": 1}


@pytest.mark.parametrize(
    ("path", "value", "expected"),
    [
        (
            "/shaker/trim",
            -7,
            {
                "shaker": {"trim": -7, "lfegain": 4.5, "output": "mono17"},
                "channeltrim": {"channels": {"c": 0.25, "lfe": -1.0, "lf": 0.0}},
            },
        ),
        (
            "/shaker/lfegain",
            8.5,
            {
                "shaker": {"trim": -3, "lfegain": 8.5, "output": "mono17"},
                "channeltrim": {"channels": {"c": 0.25, "lfe": -1.0, "lf": 0.0}},
            },
        ),
        (
            "/channeltrim/channels/c",
            -0.5,
            {
                "shaker": {"trim": -3, "lfegain": 4.5, "output": "mono17"},
                "channeltrim": {"channels": {"c": -0.5, "lfe": -1.0, "lf": 0.0}},
            },
        ),
        (
            "/channeltrim/channels/lfe",
            1.25,
            {
                "shaker": {"trim": -3, "lfegain": 4.5, "output": "mono17"},
                "channeltrim": {"channels": {"c": 0.25, "lfe": 1.25, "lf": 0.0}},
            },
        ),
    ],
)
def test_number_control_paths_use_absolute_replace_without_touching_other_values(
    path, value, expected
):
    state = {
        "shaker": {"trim": -3, "lfegain": 4.5, "output": "mono17"},
        "channeltrim": {"channels": {"c": 0.25, "lfe": -1.0, "lf": 0.0}},
    }

    apply_json_patch(state, "replace", path, value)

    assert state == expected
