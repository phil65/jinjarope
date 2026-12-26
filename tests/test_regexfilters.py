import pytest

from jinjarope.regexfilters import re_search


def test_re_search_mixed_backreferences():
    pattern = r"(?P<word>\w+) (\d+)"
    assert re_search("abc 123", pattern, r"\g<2>", r"\g<word>", r"\1") == ["123", "abc", "abc"]


@pytest.mark.parametrize("arg", [r"\bad", r"\g<unclosed", r"\g<>", r"\1x", r"\g<1>x", r"\g<a-b>"])
def test_re_search_invalid_backreference(arg: str):
    with pytest.raises(ValueError, match="Unknown argument"):
        re_search("abc", "(abc)", arg)
