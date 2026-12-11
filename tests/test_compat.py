"""Jinja2-compatible filters of `jinjarope.compat` (behaviour of Jinja2's originals)."""

import pytest

import jinjarope
from jinjarope import compat


def test_urlize_escapes_query_string_once():
    result = compat.do_urlize("go http://a.com/?a=1&b=2 now")
    assert result == ('go <a href="http://a.com/?a=1&amp;b=2">http://a.com/?a=1&amp;b=2</a> now')


def test_urlize_escapes_text_around_links():
    result = compat.do_urlize("<b> http://a.com")
    assert result == '&lt;b&gt; <a href="http://a.com">http://a.com</a>'


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("see http://a.com.", 'see <a href="http://a.com">http://a.com</a>.'),
        ("(http://a.com)", '(<a href="http://a.com">http://a.com</a>)'),
        ("http://a.com/x_(y)", '<a href="http://a.com/x_(y)">http://a.com/x_(y)</a>'),
        ("at http://a.com, then", 'at <a href="http://a.com">http://a.com</a>, then'),
    ],
)
def test_urlize_keeps_trailing_punctuation_out_of_links(text: str, expected: str):
    assert compat.do_urlize(text) == expected


def test_urlize_trim_url_limit():
    result = compat.do_urlize("http://example.com/long", trim_url_limit=10)
    assert result == '<a href="http://example.com/long">http://exa...</a>'


@pytest.mark.parametrize(
    "key",
    ["onclick=alert(1) x", "a b", "a/b", "a>b", "a=b", "a\tb"],
)
def test_xmlattr_rejects_keys_which_inject_attributes(key: str):
    with pytest.raises(ValueError, match="Invalid character"):
        compat.do_xmlattr({key: "v"})


def test_xmlattr_in_template_rejects_injecting_keys():
    env = jinjarope.Environment()
    with pytest.raises(jinjarope.TemplateRenderError):
        env.render_string("<a{{ d | xmlattr }}>", d={"onclick=alert(1) x": "v"})


def test_xmlattr_valid_keys():
    assert compat.do_xmlattr({"data-x": "<v>", "class": "c"}) == (' data-x="&lt;v&gt;" class="c"')


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (("a\n  \nb", 2), "a\n    \n  b"),
        (("a\n\nb", 2), "a\n\n  b"),
        (("a\n\nb", 2, False, True), "a\n  \n  b"),
        (("\nb", 2, True), "  \n  b"),
        (("a\nb\n", 2), "a\n  b\n"),
        (("", 2, True), "  "),
        (("a\r\nb", 2), "a\n  b"),
    ],
)
def test_indent_like_jinja2(args: tuple, expected: str):
    assert compat.do_indent(*args) == expected
