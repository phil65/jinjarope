"""Jinja2-compatible filters of `jinjarope.compat` (behaviour of Jinja2's originals)."""

from typing import TYPE_CHECKING

import minijinja
import pytest

import jinjarope
from jinjarope import compat


if TYPE_CHECKING:
    import pathlib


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


def _escaped(name: str | None) -> bool:
    return name is None or name.endswith(".html")


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ("{{ html | indent(2) }}", "<b>&amp;</b>\n  <i>"),
        ("{{ html | indent(2, first=true, blank=true) }}", "  <b>&amp;</b>\n  <i>"),
        ("{{ html | center(20) }}", "  <b>&amp;</b>\n<i>  "),
        ("{{ html | truncate }}", "<b>&amp;</b>\n<i>"),
        ("{{ html | truncate(4, true, '<', 0) }}", "<b>&lt;"),
        ("{{ text | indent }}{{ text | center(3) }}{{ text | truncate }}", "&lt; &lt; &lt;"),
        ("{% macro m() %}{{ caller()|indent }}{% endmacro %}{% call m() %}<{% endcall %}", "<"),
    ],
)
def test_filters_do_not_escape_twice(template: str, expected: str):
    env = jinjarope.Environment(autoescape=True)
    html = minijinja.safe("<b>&amp;</b>\n<i>")
    assert env.render_string(template, html=html, text="<") == expected


def test_render_filters_do_not_escape_twice(tmp_path: pathlib.Path):
    file = tmp_path / "file"
    file.write_text("<b>{{ x }}")
    loader = jinjarope.DictLoader({"a.html": "<b>{{ x }}", "a.txt": "<b>{{ x }}"})
    env = jinjarope.Environment(autoescape=_escaped, loader=loader)
    for template in (
        "{{ 'a.html' | render_template(v) }}",
        "{{ '<b>{{ x }}' | render_string(v) }}",
        "{{ file | render_file(v) }}",
    ):
        result = env.render_string(template, v={"x": "<"}, file=str(file))
        assert result == "<b>&lt;"
    # the result of a template without autoescape is no safe HTML
    result = env.render_string("{{ 'a.txt' | render_template(v) }}", v={"x": "<"})
    assert minijinja.escape("<b><") == result
    env = jinjarope.Environment(loader=loader)
    template = "{% autoescape true %}{{ 'a.txt' | render_template(v) }}{% endautoescape %}"
    assert env.render_string(template, v={"x": "<"}) == result
