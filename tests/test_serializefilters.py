import collections
import datetime as dt
from typing import TYPE_CHECKING, Any

import pytest

import jinjarope
from jinjarope import deepmerge, serializefilters


if TYPE_CHECKING:
    import pathlib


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


class RaisesWithoutArgument:
    def __init__(self, value: int = 0) -> None:
        if not value:
            raise ValueError(value)


def test_merge_does_not_create_objects_for_new_keys():
    value = RaisesWithoutArgument(1)
    assert serializefilters.merge({}, {"new": value}) == {"new": value}
    assert serializefilters.merge({"a": {}}, {"a": {"new": value}}) == {"a": {"new": value}}


def test_merge_dict_types():
    section = collections.OrderedDict(x=1)
    result = serializefilters.merge({"a": section}, {"a": {"y": 2}})
    assert result == {"a": {"x": 1, "y": 2}}
    assert isinstance(result["a"], collections.OrderedDict)
    assert section == {"x": 1}
    section = collections.defaultdict(list, x=[1])
    assert serializefilters.merge({"a": {"x": [0]}}, {"a": section}) == {"a": {"x": [0, 1]}}
    result = serializefilters.merge({"a": section}, {"a": section})
    assert result["a"]["x"] == [1, 1]
    assert result["a"]["new"] == []
    assert serializefilters.merge(section, {"y": 1}) == {"x": [1], "y": 1}


def test_merge_with_own_mergers():
    mergers = {**deepmerge.DEFAULT_MERGERS, int: lambda _merger, source, target: source + target}
    source = {"a": 2, "b": {"x": 3, "flag": True}}
    data = serializefilters.merge({"a": 1, "b": {"flag": True}}, source, mergers=mergers)
    assert data == {"a": 3, "b": {"x": 3, "flag": True}}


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


UNSAFE_YAML = [
    "!!python/object/apply:os.getcwd []",
    "!!python/name:os.getcwd",
    "!!python/object/new:pathlib.Path [a]",
    "!!python/module:os",
    "!ENV PATH",
    "!ENV [NOT_SET, default]",
    "!include other.yaml",
    "!include {urlpath: other.yaml}",
]


@pytest.mark.parametrize("value", UNSAFE_YAML)
def test_deserialize_yaml_is_safe_by_default(
    value: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
):
    exceptions = pytest.importorskip("yamling.exceptions")
    monkeypatch.chdir(tmp_path)
    tmp_path.joinpath("other.yaml").write_text("text of a file")
    with pytest.raises(exceptions.ParsingError, match="could not determine a constructor"):
        serializefilters.deserialize(f"a: {value}", "yaml")
    template = "{{ text | deserialize('yaml') }}"
    with pytest.raises(jinjarope.TemplateRenderError):
        jinjarope.Environment().render_string(template, {"text": f"a: {value}"})


def test_deserialize_yaml_inherited_files_are_safe(tmp_path: pathlib.Path):
    exceptions = pytest.importorskip("yamling.exceptions")
    parent = tmp_path / "parent.yaml"
    parent.write_text("a: 1")
    text = "INHERIT: parent.yaml\nb: 2"
    result = serializefilters.deserialize(text, "yaml", resolve_inherit=tmp_path)
    assert result == {"a": 1, "b": 2}
    parent.write_text("a: !!python/object/apply:os.getcwd []")
    with pytest.raises(exceptions.ParsingError):
        serializefilters.deserialize(text, "yaml", resolve_inherit=tmp_path)


def test_deserialize_yaml_modes(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    exceptions = pytest.importorskip("yamling.exceptions")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JINJAROPE_TEST", "value")
    tmp_path.joinpath("other.yaml").write_text("b: 1")
    env = jinjarope.Environment()
    text = "{a: !include other.yaml, e: !ENV JINJAROPE_TEST}"
    for mode in ("full", "unsafe"):
        template = f"{{{{ text | deserialize('yaml', mode='{mode}') | dump_json }}}}"
        assert env.render_string(template, {"text": text}) == '{"a": {"b": 1}, "e": "value"}'
    call = "!!python/object/apply:os.getcwd []"
    assert serializefilters.deserialize(call, "yaml", mode="unsafe") == str(tmp_path.resolve())
    with pytest.raises(exceptions.ParsingError):
        serializefilters.deserialize(call, "yaml", mode="full")
    text = "!ENV JINJAROPE_TEST"
    assert serializefilters.deserialize(text, "yaml", enable_env=True) == "value"


def test_deserialize_yaml_options(monkeypatch: pytest.MonkeyPatch):
    pytest.importorskip("yamling")
    monkeypatch.setenv("JINJAROPE_TEST", "value")
    text = "a: '{env:JINJAROPE_TEST}'\nb: 2024-01-01\nc: !var x"
    result = serializefilters.deserialize(
        text, "yaml", resolve_env_vars=True, variables={"x": 1}, verify_type=dict[str, Any]
    )
    assert result == {"a": "value", "b": DATE, "c": 1}


def test_deserialize_yaml_of_serialize():
    pytest.importorskip("yamling")
    data = {"a": (1, ("b", [2]), {"c": ()}), "d": {1, 2}, (1, 2): DATE, "n": None}
    text = serializefilters.serialize(data, "yaml", sort_keys=False)
    result = serializefilters.deserialize(text, "yaml")
    # yamling 2.2 writes tuples as lists
    assert result.pop("a") in (data.pop("a"), [1, ["b", [2]], {"c": []}])
    assert result == data
