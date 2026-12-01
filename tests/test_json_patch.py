import math

import pytest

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
        ("remove", "/missing", None, KeyError),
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


@pytest.mark.parametrize(
    ("initial", "delta", "expected"),
    [
        (10, 1, 11),
        (10, -1, 9),
        (-3, 2, -1),
        (1.5, 0.25, 1.75),
        (1.5, -0.5, 1.0),
        (0, -0.25, -0.25),
    ],
)
def test_increment_updates_existing_numeric_dictionary_values(initial, delta, expected):
    state = {"channeltrim": {"gain": initial}}

    apply_json_patch(state, "increment", "/channeltrim/gain", delta)

    assert state["channeltrim"]["gain"] == pytest.approx(expected)


def test_increment_updates_numeric_array_values():
    state = {"levels": [1.0, -2.0]}

    apply_json_patch(state, "increment", "/levels/1", 0.5)

    assert state == {"levels": [1.0, -1.5]}


@pytest.mark.parametrize(
    "delta",
    [True, False, "1", None, float("nan"), float("inf"), -float("inf")],
)
def test_increment_rejects_invalid_deltas_without_mutating_state(delta):
    state = {"gain": 2.0}

    with pytest.raises(ValueError):
        apply_json_patch(state, "increment", "/gain", delta)

    assert state == {"gain": 2.0}


@pytest.mark.parametrize(
    "initial",
    [True, "2", None, float("nan"), float("inf"), -float("inf")],
)
def test_increment_rejects_non_numeric_or_non_finite_targets(initial):
    state = {"gain": initial}

    with pytest.raises(ValueError):
        apply_json_patch(state, "increment", "/gain", 0.5)

    assert state == {"gain": initial}


def test_increment_rejects_missing_paths_and_does_not_create_them():
    state = {"channeltrim": {}}

    with pytest.raises(KeyError):
        apply_json_patch(state, "increment", "/channeltrim/lfe", 0.25)

    assert state == {"channeltrim": {}}


def test_increment_rejects_scalar_intermediate_nodes():
    state = {"channeltrim": 1}

    with pytest.raises(TypeError):
        apply_json_patch(state, "increment", "/channeltrim/lfe", 0.25)

    assert state == {"channeltrim": 1}


def test_increment_rejects_non_finite_result_without_mutating_state():
    state = {"gain": 1e308}

    with pytest.raises(ValueError):
        apply_json_patch(state, "increment", "/gain", 1e308)

    assert state == {"gain": 1e308}


def test_increment_rejects_integer_values_outside_finite_json_number_range():
    state = {"gain": 10**1000}

    with pytest.raises(ValueError):
        apply_json_patch(state, "increment", "/gain", 1)

    assert state == {"gain": 10**1000}
