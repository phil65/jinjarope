import json
from typing import TYPE_CHECKING

import pytest

import jinjarope
from jinjarope import configloaders


if TYPE_CHECKING:
    import pathlib


def test_template_file_loader_json(tmp_path: pathlib.Path):
    d = tmp_path / "example"
    d.mkdir()
    p = d / "template.json"
    p.write_text(json.dumps({"template": "{{ something }}"}))

    loader = configloaders.TemplateFileLoader(p)
    env = jinjarope.Environment(loader=loader)
    template = env.get_template("template")
    assert template.render(something="Hello, World!") == "Hello, World!"


def test_template_file_loader_toml(tmp_path: pathlib.Path):
    d = tmp_path / "example"
    d.mkdir()
    p = d / "template.toml"
    p.write_text(r"template = '{{something}}'")

    loader = configloaders.TemplateFileLoader(p)
    env = jinjarope.Environment(loader=loader)
    template = env.get_template("template")
    assert template.render(something="Hello, World!") == "Hello, World!"


def test_template_file_loader_not_found(tmp_path: pathlib.Path):
    d = tmp_path / "example"
    d.mkdir()
    p = d / "template.json"
    p.write_text(json.dumps({"template": "{{ something }}"}))

    loader = configloaders.TemplateFileLoader(p)
    env = jinjarope.Environment(loader=loader)
    with pytest.raises(jinjarope.TemplateNotFoundError):
        env.get_template("nonexistent")


def test_template_file_loader_repr(tmp_path: pathlib.Path):
    d = tmp_path / "example"
    d.mkdir()
    p = d / "template.json"
    p.write_text("{}")

    loader = configloaders.TemplateFileLoader(p)
    assert repr(loader) == f"TemplateFileLoader(path='{p.as_posix()}')"


@pytest.mark.parametrize("name", ["t.yaml", "t.yml", "t.YML"])
def test_template_file_loader_yaml(tmp_path: pathlib.Path, name: str):
    pytest.importorskip("yamling")
    path = tmp_path / name
    path.write_text("page: hi\nversion: 3\ntags: [a]\n")
    loader = configloaders.TemplateFileLoader(path)
    assert loader.list_templates() == ["page"]
    assert loader.get_source(None, "page")[0] == "hi"


def test_template_file_loader_yaml_mode(tmp_path: pathlib.Path):
    exceptions = pytest.importorskip("yamling.exceptions")
    path = tmp_path / "t.yaml"
    path.write_text("page: !!python/object/apply:os.getcwd []")
    dct = {"type": "template_file", "path": str(path)}
    with pytest.raises(exceptions.ParsingError):
        jinjarope.get_loader_from_json(dct)
    loader = jinjarope.get_loader_from_json({**dct, "mode": "unsafe"})
    assert loader
    assert loader.list_templates() == ["page"]


def test_template_file_loader_unknown_format(tmp_path: pathlib.Path):
    path = tmp_path / "t.cfg"
    path.write_text('{"a": "b"}')
    with pytest.raises(ValueError, match=r"t\.cfg"):
        configloaders.TemplateFileLoader(path)
    assert configloaders.TemplateFileLoader(path, fmt="json").list_templates() == ["a"]


if __name__ == "__main__":
    pytest.main([__file__])
