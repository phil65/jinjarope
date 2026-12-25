import pytest

import jinjarope
from jinjarope import configloaders


def test_nested_dict_loader():
    templates = {
        "example": {
            "template": "{{ something }}",
        },
    }
    loader = configloaders.NestedDictLoader(templates)
    env = jinjarope.Environment(loader=loader)
    template = env.get_template("example/template")
    assert template.render(something="Hello, World!") == "Hello, World!"


def test_nested_dict_loader_not_found():
    templates = {
        "example": {
            "template": "{{ something }}",
        },
    }
    loader = configloaders.NestedDictLoader(templates)
    env = jinjarope.Environment(loader=loader)
    with pytest.raises(jinjarope.TemplateNotFoundError):
        env.get_template("nonexistent/template")


def test_nested_dict_repr():
    templates = {
        "example": {
            "template": "{{ something }}",
        },
    }
    loader = configloaders.NestedDictLoader(templates)
    assert repr(loader) == "NestedDictLoader(mapping={'example': {'template': '{{ something }}'}})"


def test_nested_dict_list_templates():
    templates = {
        "example": {
            "template": "{{ something }}",
            "another_template": "{{ something_else }}",
        },
        "another_example": {
            "template": "{{ yet_another_thing }}",
        },
    }
    loader = configloaders.NestedDictLoader(templates)
    assert set(loader.list_templates()) == {
        "example/template",
        "example/another_template",
        "another_example/template",
    }


def test_get_source():
    templates = {
        "example": {
            "template": "{{ something }}",
        },
    }
    loader = configloaders.NestedDictLoader(templates)
    source, filename, uptodate = loader.get_source(
        jinjarope.Environment(),
        "example/template",
    )
    assert source == "{{ something }}"
    assert filename is None
    assert uptodate is not None
    assert uptodate() is True


def test_get_source_not_found():
    templates = {
        "example": {
            "template": "{{ something }}",
        },
    }
    loader = configloaders.NestedDictLoader(templates)
    with pytest.raises(jinjarope.TemplateNotFoundError):
        loader.get_source(jinjarope.Environment(), "nonexistent/template")


def test_path_through_template_is_not_found():
    loader = configloaders.NestedDictLoader({"a": "text"})
    with pytest.raises(jinjarope.TemplateNotFoundError):
        loader.get_source(None, "a/b")
    env = jinjarope.Environment(loader=loader | jinjarope.DictLoader({"a/b": "fallback"}))
    assert env.render_template("a/b") == "fallback"


if __name__ == "__main__":
    pytest.main([__file__])
