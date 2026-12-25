"""Inspection filters for the lazily imported filters and for all kinds of callables."""

import collections
import functools
import pathlib
from typing import TYPE_CHECKING

import pytest

import jinjarope
from jinjarope import inspectfilters


if TYPE_CHECKING:
    from fractions import Fraction


Point = collections.namedtuple("Point", "x y", defaults=[0])  # noqa: PYI024


def uses_missing_name(a: int, /, b: Fraction, *args: str, c: int = 1, d: int, **kw: int) -> str:
    return ""


class WithInit:
    def __init__(self, a, b=1): ...
    def method(self, x, *, y=2): ...
    @classmethod
    def create(cls, z): ...
    def __call__(self, value): ...


class WithNew:
    def __new__(cls, a):
        return super().__new__(cls)


class Empty: ...


@pytest.fixture
def env():
    return jinjarope.Environment()


def test_filters_describe_the_function_behind_a_filter(env):
    doc = env.render_string("{{ filters.get_doc | get_doc }}")
    assert doc == inspectfilters.get_doc(inspectfilters.get_doc)
    assert doc.startswith("Get __doc__ for given object.")
    spec = env.render_string("{{ (filters.get_argspec | get_argspec)[0] }}")
    assert spec == "['obj', 'remove_self']"
    file = env.render_string("{{ filters.get_file | get_file }}")
    assert pathlib.Path(file) == pathlib.Path(inspectfilters.__file__)
    link = env.render_string("{{ 'x' | autoref_link(filters.slugify) }}")
    assert link == "[x][jinjarope.textfilters.slugify]"
    annotations = env.render_string("{{ filters.slugify | get_annotations }}")
    assert annotations == "{'text': 'str | os.PathLike[str]', 'return': 'str'}"


def test_type_tests_look_at_the_function_behind_a_filter(env):
    for name in ("function", "routine"):
        assert env.render_string(f"{{{{ filters.slugify is {name} }}}}") == "True"
        assert env.render_string(f"{{{{ 1 is {name} }}}}") == "False"
    assert env.render_string("{{ filters.slugify is class }}") == "False"
    assert env.render_string("{{ filters.slugify is coroutinefunction }}") == "False"
    assert env.render_string("{{ cls is class }}", cls=Empty) == "True"


def test_get_annotations():
    result = inspectfilters.get_annotations(uses_missing_name)
    assert result["b"] == "Fraction"
    assert result["return"] == "str"
    assert inspectfilters.get_annotations(WithInit.__init__) == {}
    assert inspectfilters.get_annotations(test_get_annotations) == {}


def test_get_argspec():
    spec = inspectfilters.get_argspec(uses_missing_name)
    assert spec.args == ["a", "b"]
    assert (spec.varargs, spec.varkw) == ("args", "kw")
    assert spec.defaults is None
    assert spec.kwonlyargs == ["c", "d"]
    assert spec.kwonlydefaults == {"c": 1}
    assert spec.annotations["b"] == "Fraction"
    assert spec.annotations["return"] == "str"


@functools.cache
def cached(a, b=1): ...


@pytest.mark.parametrize(
    ("obj", "args", "defaults"),
    [
        (Point, ["x", "y"], (0,)),
        (WithNew, ["a"], None),
        (WithInit, ["a", "b"], (1,)),
        (Empty, [], None),
        (WithInit(1).method, ["x"], None),
        (WithInit.create, ["z"], None),
        (WithInit(1), ["value"], None),
        (len, ["obj"], None),
        (functools.partial(WithInit, 1), ["b"], (1,)),
        (cached, ["a", "b"], (1,)),
    ],
)
def test_get_argspec_of_callables(obj, args, defaults):
    spec = inspectfilters.get_argspec(obj)
    assert (spec.args, spec.varargs, spec.varkw, spec.defaults) == (args, None, None, defaults)


@pytest.mark.parametrize(
    ("obj", "args"),
    [
        (Point, ["_cls", "x", "y"]),
        (WithNew, ["cls", "a"]),
        (WithInit, ["self", "a", "b"]),
        (Empty, ["self"]),
        (WithInit(1).method, ["self", "x"]),
        (WithInit.create, ["cls", "z"]),
        (WithInit(1), ["self", "value"]),
        (len, ["obj"]),
    ],
)
def test_get_argspec_with_self(obj, args):
    assert inspectfilters.get_argspec(obj, remove_self=False).args == args


def test_get_argspec_without_signature():
    spec = inspectfilters.get_argspec(dict)
    assert (spec.args, spec.varargs, spec.varkw) == ([], "args", "kwargs")
    with pytest.raises(TypeError, match="1 is not callable"):
        inspectfilters.get_argspec(1)
