from typing import TYPE_CHECKING, Any

import pytest
from upath import UPath

import jinjarope
from jinjarope import envglobals


if TYPE_CHECKING:
    import pathlib


def test_prefix_loader():
    loader = "test" / jinjarope.DictLoader({"a": "b"})
    env = jinjarope.Environment(loader=loader)
    assert env.render_template("test/a") == "b"
    assert "test/a" in loader
    loader1 = jinjarope.PrefixLoader({"prefix": jinjarope.DictLoader({})})
    loader2 = jinjarope.PrefixLoader({"prefix": jinjarope.DictLoader({})})
    assert loader1 == loader2
    assert len({loader1, loader2}) == 1
    assert repr(loader1)


def test_loader_getitem():
    loader = jinjarope.DictLoader({"a": "{{ 1 + 1 }}"})
    assert loader["a"].render() == "2"
    assert loader.get_template_source("a") == "{{ 1 + 1 }}"


def test_function_loader():
    def load_fn(path: str) -> str:
        return "abc"

    loader1 = jinjarope.FunctionLoader(load_fn)
    loader2 = jinjarope.FunctionLoader(load_fn)
    assert loader1 == loader2
    assert len({loader1, loader2}) == 1
    assert repr(loader1)


def test_packageloader():
    loader1 = jinjarope.PackageLoader("jinjarope")
    loader2 = jinjarope.PackageLoader(jinjarope)
    assert loader1 == loader2
    assert len({loader1, loader2}) == 1
    assert repr(loader1)


def test_filesystemloader():
    loader1 = jinjarope.FileSystemLoader("")
    loader2 = jinjarope.FileSystemLoader("")
    assert loader1 == loader2
    assert len({loader1, loader2}) == 1
    assert repr(loader1)


def test_filesystemloader_add_preserves_options(tmp_path: pathlib.Path):
    extra = tmp_path / "extra"
    extra.mkdir()
    (tmp_path / "page").write_text('Café: {% include "menu" %}', encoding="latin-1")
    (extra / "menu").write_text("thé", encoding="latin-1")
    loader = jinjarope.FileSystemLoader(tmp_path, encoding="latin-1", followlinks=True)
    other = jinjarope.FileSystemLoader(extra, encoding="latin-1", followlinks=True)
    for addition in (extra, other):
        combined = loader + addition
        assert combined.encoding == "latin-1"
        assert combined.followlinks is True
        assert combined["page"].render() == "Café: thé"


def test_choiceloader():
    ld = jinjarope.DictLoader({"path": "content"})
    loader = jinjarope.ChoiceLoader([ld])
    assert repr(loader)
    assert bool(loader)
    assert list(loader) == [ld]


def _load(name: str) -> str | None:
    return "hi" if name == "a" else None


@pytest.mark.parametrize(
    ("loader", "name"),
    [
        (jinjarope.FunctionLoader(_load), "a"),
        (jinjarope.DictLoader({}) | jinjarope.FunctionLoader(_load), "a"),
        ("p" / jinjarope.FunctionLoader(_load), "p/a"),
        (jinjarope.RewriteLoader(jinjarope.FunctionLoader(_load), lambda _path, text: text), "a"),
        (jinjarope.FsSpecProtocolPathLoader(), "tests/testresources/testfile.jinja"),
        (jinjarope.get_loader(fsspec_paths=True), "tests/testresources/testfile.jinja"),
        (jinjarope.DictLoader({"./a": "hi"}), "./a"),
        (jinjarope.DictLoader({"a": "hi"}), "./a"),
        (jinjarope.DictLoader({"x://a/b": "hi"}), "x://a/b"),
    ],
)
def test_contains(loader: jinjarope.BaseLoader, name: str):
    env = jinjarope.Environment(loader=loader)
    for container in (loader, env):
        assert name in container
        assert "missing" not in container
    assert env.render_string("{{ name is template }}", name=name) == "True"
    assert env.render_string("{{ 'missing' is template }}") == "False"


def test_contains_with_file_url(tmp_path: pathlib.Path):
    path = tmp_path / "x.jinja"
    path.write_text("hi")
    env = jinjarope.Environment()
    assert "x.jinja" not in env
    env.setup_loader()
    assert path.as_uri() in env
    assert path in env
    assert f"{path.as_uri()}.missing" not in env


def test_contains_with_undecodable_file(tmp_path: pathlib.Path):
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\xff")
    loader = jinjarope.FileSystemLoader(tmp_path)
    assert "logo.png" not in loader
    assert "logo.png" not in jinjarope.Environment(loader=loader)


@pytest.mark.parametrize(
    "name", ["x" * 300, "a line\nand {{ another }}\n" * 300, "missing-dep://x"]
)
def test_names_that_cannot_be_loaded(name: str, monkeypatch: pytest.MonkeyPatch):
    def load_file(path: str) -> str:
        if path.startswith("missing-dep://"):
            raise ImportError("Install missing-dep")
        return load_file_cached(path)

    load_file_cached = envglobals.load_file_cached
    monkeypatch.setattr(envglobals, "load_file_cached", load_file)
    env = jinjarope.Environment()
    env.setup_loader()
    assert name not in env
    assert env.render_string("{{ name is template }}", name=name) == "False"


@pytest.mark.parametrize(
    ("dct", "expected"),
    [
        ({"type": "dict", "mapping": {"a": "b"}}, jinjarope.DictLoader({"a": "b"})),
        (
            {"type": "dict", "mapping": {"a": "b"}, "prefix": "p"},
            jinjarope.PrefixLoader({"p": jinjarope.DictLoader({"a": "b"})}),
        ),
        (
            {"type": "prefix", "mapping": {"p": {"type": "dict", "mapping": {"a": "b"}}}},
            jinjarope.PrefixLoader({"p": jinjarope.DictLoader({"a": "b"})}),
        ),
        (
            {
                "type": "choice",
                "loaders": [
                    {"type": "filesystem", "searchpath": "x"},
                    {"type": "dict", "mapping": {"a": "b"}},
                ],
            },
            jinjarope.ChoiceLoader([
                jinjarope.FileSystemLoader("x"),
                jinjarope.DictLoader({"a": "b"}),
            ]),
        ),
    ],
)
def test_from_json(dct: dict[str, Any], expected: jinjarope.BaseLoader):
    assert jinjarope.get_loader_from_json(dct) == expected


def test_from_json_nested_dict_loader():
    env = jinjarope.Environment(loader={"type": "nested_dict", "mapping": {"x": {"a": "b"}}})
    assert env.render_template("x/a") == "b"


def test_from_json_rewrite_loader():
    env = jinjarope.Environment(
        loader={
            "type": "rewrite",
            "loader": {"type": "dict", "mapping": {"a": "b"}},
            "rewrite_fn": lambda _path, text: text.upper(),
        }
    )
    assert env.render_template("a") == "B"


def test_rewrite_loader_in_a_jinjafile(tmp_path: pathlib.Path):
    path = tmp_path / "file.toml"
    path.write_text("""
[[loaders]]
type = "rewrite"
rewrite_fn = "posixpath.join"
loader = {type = "dict", mapping = {"a" = "b"}}
""")
    env = jinjarope.Environment()
    env.load_jinja_file(path)
    assert env.render_template("a") == "a/b"


def test_from_json_unknown_type():
    with pytest.raises(ValueError, match="Unknown loader type 'bogus'"):
        jinjarope.get_loader_from_json({"type": "bogus"})


def test_from_json_knows_classes_defined_later():
    jinjarope.loaders.from_json({"type": "dict", "mapping": {}})
    kls = type("UpperLoader", (jinjarope.DictLoader,), {"ID": "test_upper"})
    loader = jinjarope.loaders.from_json({"type": "test_upper", "mapping": {"a": "b"}})
    assert type(loader) is kls
    assert jinjarope.get_loader_cls_by_id("test_upper") is kls


def test_get_loader_for_path_objects(tmp_path: pathlib.Path):
    (tmp_path / "a.md").write_text("text")
    for path in (tmp_path, str(tmp_path), UPath(tmp_path)):
        loader = jinjarope.get_loader(path)
        assert isinstance(loader, jinjarope.FileSystemLoader)
        assert "a.md" in loader
    loader = jinjarope.get_loader(UPath("memory://folder"))
    assert isinstance(loader, jinjarope.FsSpecFileSystemLoader)
    with pytest.raises(TypeError, match="single path"):
        jinjarope.get_loader("a", "b")


def test_prefix_with_delimiter():
    inner = jinjarope.DictLoader({"x.md": "api"})
    dct = {"type": "dict", "mapping": {"x.md": "api"}, "prefix": "docs/api"}
    env = jinjarope.Environment(loader=dct)
    assert env.list_templates() == ["docs/api/x.md"]
    assert env.render_template("docs/api/x.md") == "api"
    assert "docs/api/x.md" in env
    assert "docs/x.md" not in env
    docs = jinjarope.DictLoader({"x.md": "docs", "api/y.md": "y", "api/x.md": "hidden"})
    loader = jinjarope.PrefixLoader({"docs": docs, "docs/api": inner})
    expected = {"docs/x.md": "docs", "docs/api/x.md": "api", "docs/api/y.md": "y"}
    assert {name: loader.get_template_source(name) for name in expected} == expected
    assert set(loader.list_templates()) == set(expected)
    assert loader.get_loader("docs/api/x.md") == (inner, "x.md")
    with pytest.raises(jinjarope.TemplateNotFoundError, match="docs/api/z"):
        loader.get_source(None, "docs/api/z")


if __name__ == "__main__":
    pytest.main([__file__])
