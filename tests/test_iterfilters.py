import itertools

import pytest

import jinjarope
from jinjarope import iterfilters


def test_zip_longest_fills_with_fillvalue():
    result = iterfilters.zip_longest("ABCD", "xy", fillvalue="-")
    assert ["".join(i) for i in result] == ["Ax", "By", "C-", "D-"]
    assert list(iterfilters.zip_longest([1, 2], [3])) == [(1, 3), (2, None)]
    assert list(iterfilters.zip_longest([1, 2], [3], fillvalue=0)) == [(1, 3), (2, 0)]


def test_zip_longest_in_template():
    env = jinjarope.Environment()
    template = "{% for i in 'ABC' | zip_longest('xy', fillvalue='-') %}{{ i | join }} {% endfor %}"
    assert env.render_string(template) == "Ax By C- "


def test_repeat():
    assert list(iterfilters.repeat("x", 2)) == ["x", "x"]
    assert list(itertools.islice(iterfilters.repeat("x", 0), 3)) == []
    assert list(itertools.islice(iterfilters.repeat("x"), 3)) == ["x", "x", "x"]


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({}, {"a": ["a", "a"], "b": ["b"]}),
        ({"natural_sort": True}, {"a": ["a", "a"], "b": ["b"]}),
        ({"sort_groups": False}, {"a": ["a", "a"], "b": ["b"]}),
        ({"sort_groups": False, "reverse": True}, {"a": ["a", "a"], "b": ["b"]}),
    ],
)
def test_groupby_keeps_all_items(kwargs: dict[str, bool], expected: dict[str, list[str]]):
    assert iterfilters.groupby(["a", "b", "a"], **kwargs) == expected


def test_groupby_first_letter_with_mixed_case():
    result = iterfilters.groupby_first_letter(["apple", "Avocado", "Banana", "apricot"])
    assert result == {"A": ["Avocado", "apple", "apricot"], "B": ["Banana"]}
    items = [{"name": "apple"}, {"name": "Avocado"}, {"name": "Banana"}]
    result = iterfilters.groupby_first_letter(items, keyfunc=lambda x: x["name"])
    assert {k: [i["name"] for i in v] for k, v in result.items()} == {
        "A": ["Avocado", "apple"],
        "B": ["Banana"],
    }
