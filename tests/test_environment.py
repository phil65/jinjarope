import gc
import inspect
from typing import TYPE_CHECKING
import weakref

import pytest

import jinjarope


if TYPE_CHECKING:
    import pathlib


def test_environment_init():
    env = jinjarope.Environment()
    assert isinstance(env, jinjarope.TemplateEngine)
    assert env.undefined == "strict"
    assert env.trim_blocks is True
    assert env.auto_reload is False
    assert repr(env) == "Environment()"


def test_environment_contains():
    env = jinjarope.Environment(
        undefined="strict",
        trim_blocks=True,
        auto_reload=False,
    )
    env.loader = jinjarope.DictLoader({"home.html": "Home", "about.html": "About"})

    assert "home.html" in env
    assert "about.html" in env
    assert "nonexistent.html" not in env


def test_getitem():
    env = jinjarope.Environment()
    env.loader = jinjarope.DictLoader({"home.html": "Home", "about.html": "About"})

    assert env["home.html"].render() == "Home"
    assert env["about.html"].render() == "About"
    with pytest.raises(jinjarope.TemplateNotFoundError):
        env["nonexistent.html"]


def test_inherit_from():
    env1 = jinjarope.Environment()
    env1.globals["global_var"] = "Global Variable"
    env2 = jinjarope.Environment()
    env2.inherit_from(env1)
    assert "global_var" in env2.globals
    assert env2.globals["global_var"] == "Global Variable"


def test_inherit_from_keeps_items_bound_to_the_environment():
    """`render_string` & co. use the environment they are called in, not the inherited one."""
    parent = jinjarope.Environment(loader=jinjarope.DictLoader({"t": "parent"}))
    parent.globals["g"] = "parent"
    parent.filters["shout"] = str.upper
    child = jinjarope.Environment()
    child.inherit_from(parent)
    child.loader = jinjarope.DictLoader({"t": "child", "only_child": "x"})
    child.globals["g"] = "child"
    child.filters["whisper"] = str.lower
    assert child.render_string("{{ '{{ g }}' | render_string }}") == "child"
    assert child.render_string("{{ 't' | render_template }}") == "child"
    assert child.render_string("{{ 'g' | evaluate }}") == "child"
    assert child.render_string("{{ 'only_child' is template }}") == "True"
    assert child.render_string("""{{ "{{ 'aB' | shout | whisper }}" | render_string }}""") == "ab"
    assert child.globals["filters"] is child.filters
    assert child.globals["tests"] is child.tests
    assert parent.render_string("{{ '{{ g }}' | render_string }}") == "parent"


def test_inherit_from_copies_replaced_builtin_items():
    parent = jinjarope.Environment()
    parent.filters["render_string"] = lambda _text: "custom"
    parent.tests["template"] = lambda _name: True
    child = jinjarope.Environment()
    child.inherit_from(parent)
    assert child.render_string("{{ 'x' | render_string }}{{ 'x' is template }}") == "customTrue"


def test_add_template():
    env = jinjarope.Environment()
    env.loader = jinjarope.DictLoader({})
    env.add_template("tests/testresources/testfile.jinja")
    assert "tests/testresources/testfile.jinja" in env
    assert env["tests/testresources/testfile.jinja"].render() == "CONTENT!"


def test_add_template_path():
    env = jinjarope.Environment()
    env.add_template_path("templates")
    assert "templates" in env._extra_paths
    assert isinstance(env.loader, jinjarope.FileSystemLoader)


def test_add_template_path_skips_only_known_paths(tmp_path: pathlib.Path):
    for name in "abc":
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name}.jinja").write_text(name)
    env = jinjarope.Environment()
    env.add_template_path(tmp_path / "a")
    env.add_template_path(tmp_path / "a", str(tmp_path / "a"), tmp_path / "b", tmp_path / "c")
    assert env.list_templates() == ["a.jinja", "b.jinja", "c.jinja"]
    assert isinstance(env.loader, jinjarope.ChoiceLoader)
    assert len(env.loader.loaders) == 3  # noqa: PLR2004


def test_added_loader_does_not_change_other_environments():
    loader = jinjarope.ChoiceLoader([jinjarope.DictLoader({"a": "parent"})])
    parent = jinjarope.Environment(loader=loader)
    child = jinjarope.Environment()
    child.inherit_from(parent)
    child._add_loader({"a": "child", "b": "child"})
    assert child.render_template("a") == "child"
    assert parent.render_template("a") == "parent"
    assert parent.list_templates() == ["a"]
    assert parent.loader is loader


def test__add_loader():
    env = jinjarope.Environment()
    env._add_loader("templates")
    assert isinstance(env.loader, jinjarope.FileSystemLoader)
    env._add_loader({"home.html": "Home"})
    assert isinstance(env.loader, jinjarope.ChoiceLoader)
    assert isinstance(env.loader.loaders[0], jinjarope.DictLoader)
    assert isinstance(env.loader.loaders[1], jinjarope.FileSystemLoader)


def test_render_condition():
    env = jinjarope.Environment()
    assert env.render_condition("{{ 1 == 1 }}") is True
    assert env.render_condition("{{ 1 == 2 }}") is False
    assert env.render_condition("{{ var == 'value' }}", {"var": "value"}) is True
    assert env.render_condition("{{ var == 'value' }}", {"var": "other"}) is False


def test_render_string():
    env = jinjarope.Environment()
    result = env.render_string("Hello, {{ name }}!", {"name": "World"})
    assert result == "Hello, World!"


def test_render_file(tmp_path: pathlib.Path):
    env = jinjarope.Environment()
    file = tmp_path / "test.txt"
    file.write_text("Hello, {{ name }}!")
    result = env.render_file(file, {"name": "World"})
    assert result == "Hello, World!"


def test_render_template():
    env = jinjarope.Environment()
    env.loader = jinjarope.DictLoader({"home.html": "Hello, {{ name }}!"})
    result = env.render_template("home.html", {"name": "World"})
    assert result == "Hello, World!"


def test_render_template_block():
    env = jinjarope.Environment()
    dct = {"home.html": "{% block greeting %}Hello, {{ name }}!{% endblock %}"}
    env.loader = jinjarope.DictLoader(dct)
    result = env.render_template("home.html", {"name": "World"}, block_name="greeting")
    assert result == "Hello, World!"


def test_render_template_block_not_found():
    env = jinjarope.Environment()
    dct = {"home.html": "{% block greeting %}Hello, {{ name }}!{% endblock %}"}
    env.loader = jinjarope.DictLoader(dct)
    with pytest.raises(jinjarope.BlockNotFoundError):
        env.render_template("home.html", {"name": "World"}, block_name="farewell")


def test_with_globals():
    env = jinjarope.Environment()
    assert "name" not in env.globals
    with env.with_globals(name="World"):
        assert env.globals["name"] == "World"
        print(list(env.globals.keys()))
    assert "name" not in env.globals


def test_with_globals_does_not_leak_into_loaded_templates():
    env = jinjarope.Environment(loader=jinjarope.DictLoader({"t": "{{ a | default('unset') }}"}))
    template = env.get_template("t")
    with env.with_globals(a="TEMP"):
        assert template.render() == "TEMP"
    assert template.render() == "unset"
    assert env.get_template("t").render() == "unset"


def test_with_globals_restores_on_exception():
    env = jinjarope.Environment()
    env.globals["b"] = "old"
    with pytest.raises(RuntimeError), env.with_globals(b=1, c=2):
        raise RuntimeError
    assert env.globals["b"] == "old"
    assert "c" not in env.globals


def test_setup_loader():
    env = jinjarope.Environment()
    env.setup_loader(dir_paths=["testresources"])
    assert isinstance(env.loader, jinjarope.ChoiceLoader)


def test_evaluate():
    env = jinjarope.Environment()
    result = env.evaluate("1 + 1")
    assert result == 2  # noqa: PLR2004


def test_evaluate_returns_stdout_and_keeps_globals_clean():
    env = jinjarope.Environment()
    result = env.evaluate("print('hi')\nx = 5\nx + 1")
    assert result == "hi\n6"
    assert "x" not in env.globals
    assert "__builtins__" not in env.globals


def test_evaluate_uses_context():
    env = jinjarope.Environment()
    assert env.evaluate("y * 2", context={"y": 21}) == 42  # noqa: PLR2004
    assert "y" not in env.globals


def test_evaluate_does_not_swap_sys_stdout(monkeypatch):
    import sys

    seen = []

    class Spy:
        def write(self, s: str) -> int:
            seen.append(s)
            return len(s)

        def flush(self) -> None:
            pass

    spy = Spy()
    monkeypatch.setattr(sys, "stdout", spy)
    env = jinjarope.Environment()
    assert env.evaluate("import sys\nsys.stdout is __spy__", context={"__spy__": spy}) is True
    assert seen == []


def test_get_config():
    env = jinjarope.Environment(trim_blocks=True)
    config = env.get_config()
    assert config.trim_blocks is True


if __name__ == "__main__":
    pytest.main([__file__])


def test_autoescape_callable_gets_none_for_template_strings():
    seen: list[str | None] = []

    def autoescape(name: str | None) -> bool:
        seen.append(name)
        return name is None or name.endswith(".html")

    loader = jinjarope.DictLoader({"a.html": "{{ x }}", "b.txt": "{{ x }}"})
    env = jinjarope.Environment(autoescape=autoescape, loader=loader)
    assert env.render_string("{{ x }}", x="<b>") == "&lt;b&gt;"
    assert env.render_template("a.html", x="<b>") == "&lt;b&gt;"
    assert env.render_template("b.txt", x="<b>") == "<b>"
    assert seen == [None, "a.html", "b.txt"]


def test_environments_are_freed():
    refs = []
    for _ in range(3):
        env = jinjarope.Environment(loader=jinjarope.DictLoader({"a": "{{ 'b' is template }}"}))
        env.filters["name"] = jinjarope.pass_environment(lambda env, value: env.engine_name + value)
        assert env.render_template("a") == "False"
        assert env.render_string("{{ '{{ 1 }}' | render_string }}{{ '!' | name }}") == "1minijinja!"
        refs.append(weakref.ref(env))
    del env
    gc.collect()
    assert [ref() for ref in refs] == [None] * 3


def test_template_handle_keeps_environment():
    template = jinjarope.Environment().from_string("{{ '{{ 1 }}' | render_string }}")
    gc.collect()
    assert template.render() == "1"


def test_bound_filters_outside_of_templates():
    env = jinjarope.Environment()
    render_string = env.filters["render_string"]
    assert render_string("{{ a }}", a=1) == "1"
    assert inspect.signature(render_string) == inspect.signature(env.render_string)
    assert render_string.__name__ == "render_string"
    del env
    gc.collect()
    with pytest.raises(ReferenceError, match="doesn't exist any more"):
        render_string("")
