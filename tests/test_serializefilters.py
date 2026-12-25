import datetime as dt
from typing import Any

import pytest

import jinjarope
from jinjarope import serializefilters


DATE = dt.date(2024, 1, 1)


@pytest.mark.parametrize("value", [0, False, "", [], {}])
def test_dig_returns_falsy_values(value: Any):
    data = {"a": {"b": value}}
    assert serializefilters.dig(data, "a", "b") == value
    assert serializefilters.dig(data, "a", "b") is not None
    assert serializefilters.dig(data, "a", "b", keep_path=True) == data


def test_dig_falsy_value_in_template():
    env = jinjarope.Environment()
    template = "{{ {'plugin': {'enabled': false}} | dig('plugin', 'enabled') is none }}"
    assert env.render_string(template) == "False"


@pytest.mark.parametrize("data", [{"a": "text"}, {"a": 5}, {"a": None}, {"a": {}}, {}])
@pytest.mark.parametrize("keep_path", [False, True])
def test_dig_missing_path(data: dict[str, Any], keep_path: bool):
    assert serializefilters.dig(data, "a", "b", "c", keep_path=keep_path) is None
    assert serializefilters.dig(data, "a", "b", keep_path=keep_path) is None


def test_dig_into_lists():
    data = {"plugins": ["search", {"mkdocstrings": {"enabled": False}}]}
    assert serializefilters.dig(data, "plugins", "search") == "search"
    assert serializefilters.dig(data, "plugins", "search", "lang") is None
    assert serializefilters.dig(data, "plugins", "mkdocstrings", "enabled") is False
    assert serializefilters.dig(data, "plugins", "search", dig_yaml_lists=False) is None
    assert serializefilters.dig(data, "plugins", dig_yaml_lists=False) == data["plugins"]


def test_merge_values_of_types_without_default():
    result = serializefilters.merge({"p": {"keep": 1}}, {"p": {"released": DATE}})
    assert result == {"p": {"keep": 1, "released": DATE}}
    assert serializefilters.merge({"a": 1}, {"released": DATE}) == {"a": 1, "released": DATE}
    newer = dt.date(2025, 1, 1)
    assert serializefilters.merge({"released": DATE}, {"released": newer}) == {"released": newer}


def test_merge_does_not_share_new_containers_with_source():
    source: dict[str, Any] = {"new": {"b": [1]}, "list": [1]}
    result = serializefilters.merge({"a": 1}, source)
    result["new"]["b"].append(2)
    result["list"].append(2)
    assert source == {"new": {"b": [1]}, "list": [1]}


def test_dig_keep_path_with_repeated_keys():
    data = {"tool": {"poetry": {"tool": {"x": 1}}}}
    result = serializefilters.dig(data, "tool", "poetry", "tool", keep_path=True)
    assert result == {"tool": {"poetry": {"tool": {"x": 1}}}}
    assert data == {"tool": {"poetry": {"tool": {"x": 1}}}}
    data = {"a": {"b": {"a": "text"}}}
    assert serializefilters.dig(data, "a", "b", "a", keep_path=True) == data


@pytest.mark.parametrize("item", [1, None, "searching", ["search"]])
def test_dig_skips_other_list_items(item):
    data = {"plugins": [item, {"search": 2}]}
    assert serializefilters.dig(data, "plugins", "search") == 2  # noqa: PLR2004
