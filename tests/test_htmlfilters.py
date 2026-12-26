from html.parser import HTMLParser

import pytest

import jinjarope
from jinjarope import htmlfilters


class _Tags(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def test_ansi2html_uses_css_property_names():
    result = htmlfilters.ansi2html("\033[31;1;4mHello\033[0m")
    style = "color: red; font-weight: bold; text-decoration: underline"
    assert result == f'<span style="{style}">Hello</span>'
    result = htmlfilters.ansi2html("\033[3mitalic\033[0m")
    assert result == '<span style="font-style: italic">italic</span>'
    for style in htmlfilters.ANSI_STYLES.values():
        assert not any("_" in name for name in style)


@pytest.mark.parametrize(
    ("start", "reset"),
    [(1, 22), (2, 22), (3, 23), (4, 24), (5, 25), (6, 25), (8, 28), (9, 29), (31, 39), (37, 39)],
)
def test_ansi2html_partial_resets(start: int, reset: int):
    result = htmlfilters.ansi2html(f"\033[{start}mstyled\033[{reset}m plain")
    assert result.startswith("<span style=")
    assert result.endswith(">styled</span> plain")


def test_ansi2html_partial_reset_keeps_other_styles():
    result = htmlfilters.ansi2html("\033[1;31mboth\033[39m bold\033[22m plain")
    assert result == (
        '<span style="font-weight: bold; color: red">both</span>'
        '<span style="font-weight: bold"> bold</span> plain'
    )
    # reset and new color in one sequence
    result = htmlfilters.ansi2html("\033[31mred\033[39;32mgreen\033[0m")
    assert result == '<span style="color: red">red</span><span style="color: green">green</span>'


@pytest.mark.parametrize("color", ["38;5;22", "38;2;22;0;39", "48;5;0"])
def test_ansi2html_extended_colors_are_no_resets(color: str):
    styles = {1: {"font-weight": "bold"}}
    result = htmlfilters.ansi2html(f"\033[1m\033[{color}mbold\033[39;49;22m plain", styles)
    assert result.endswith('<span style="font-weight: bold">bold</span> plain')


@pytest.mark.parametrize(
    ("url_a", "url_b", "expected"),
    [
        ("https://a.com/x", "https://b.com/y#z", "https://b.com/y#z"),
        ("docs/page.md", "https://b.com/y", "https://b.com/y"),
        ("http://a.com/x", "https://a.com/x", "https://a.com/x"),
        ("https://a.com/x/z", "https://a.com/y", "../y"),
        ("docs/page.md", "docs/other.md#z", "other.md#z"),
        ("docs/page.md", "Note: other.md", "../Note: other.md"),
    ],
)
def test_relative_url(url_a: str, url_b: str, expected: str):
    assert htmlfilters.relative_url(url_a, url_b) == expected


def test_ansi2html_full_reset():
    red, bold = '<span style="color: red">', '<span style="font-weight: bold">'
    assert htmlfilters.ansi2html("\033[31mred\033[0m plain") == f"{red}red</span> plain"
    assert htmlfilters.ansi2html("\033[31mred\033[m plain") == f"{red}red</span> plain"
    result = htmlfilters.ansi2html("\033[31mred\033[0;1mbold")
    assert result == f"{red}red</span>{bold}bold</span>"


def test_ansi2html_partial_reset_with_custom_styles():
    styles = {41: {"background": "red"}, 91: {"color": "salmon"}}
    result = htmlfilters.ansi2html("\033[41;91ma\033[39mb\033[49mc", styles)
    assert result == (
        '<span style="background: red; color: salmon">a</span>'
        '<span style="background: red">b</span>c'
    )


@pytest.mark.parametrize(("position", "html"), [("head", "<header>"), ("body", "<body-content>")])
def test_inject_javascript_rejects_tag_prefixes(position: htmlfilters.Position, html: str):
    with pytest.raises(ValueError, match=f"Could not find {position} tag"):
        htmlfilters.inject_javascript(html, "run()", position=position)


@pytest.mark.parametrize(
    ("position", "expected"),
    [
        ("head", '<HEAD lang="en">|x</HEAD><Body>y</Body>'),
        ("end_head", '<HEAD lang="en">x|</HEAD><Body>y</Body>'),
        ("body", '<HEAD lang="en">x</HEAD><Body>|y</Body>'),
        ("end_body", '<HEAD lang="en">x</HEAD><Body>y|</Body>'),
    ],
)
def test_inject_javascript_preserves_tag_case(position: htmlfilters.Position, expected: str):
    result = htmlfilters.inject_javascript(
        '<HEAD lang="en">x</HEAD><Body>y</Body>', "run()", position=position
    )
    assert result == expected.replace("|", "<script>run()</script>")


def test_ansi2html_escapes_text():
    result = htmlfilters.ansi2html('a<b \033[31mvector<int> & "x"\033[0m <i>')
    span = '<span style="color: red">'
    assert result == f'a&lt;b {span}vector&lt;int&gt; &amp; "x"</span> &lt;i&gt;'


@pytest.mark.parametrize("filters", ["ansi2html", "escape | ansi2html", "e | ansi2html"])
def test_ansi2html_escapes_only_once(filters: str):
    template = f"{{{{ text | {filters} }}}}"
    result = jinjarope.Environment().render_string(template, text="\033[31m1<2\033[0m &")
    assert result == '<span style="color: red">1&lt;2</span> &amp;'


ATTR_VALUES = ['a 5" screen', '" x="y', "it's", "a & b", "<b>", "&amp;", "\"'"]


@pytest.mark.parametrize("value", ATTR_VALUES)
def test_attribute_values_are_kept(value: str):
    elem = htmlfilters.wrap_in_elem("<i>x</i>", "p", title=value)
    assert _Tags(elem).tags == [("p", {"title": value}), ("i", {})]
    assert elem.endswith("><i>x</i></p>")
    link = htmlfilters.html_link("<i>x</i>", value, title=value)
    assert _Tags(link).tags == [("a", {"href": value, "title": value}), ("i", {})]
    assert link.endswith("><i>x</i></a>")


@pytest.mark.parametrize("value", ATTR_VALUES)
@pytest.mark.parametrize("filter_name", ["escape", "e", "forceescape"])
def test_escaped_attribute_values_are_not_escaped_again(value: str, filter_name: str):
    template = f"{{{{ 'x' | html_link(v | {filter_name}, title=v | {filter_name}) }}}}"
    result = jinjarope.Environment().render_string(template, v=value)
    assert _Tags(result).tags == [("a", {"href": value, "title": value})]


def test_quotes_in_safe_attribute_values():
    template = """{{ 'x' | wrap_in_elem('p', data=v | safe) }}"""
    result = jinjarope.Environment().render_string(template, v='{"a": 1}')
    assert _Tags(result).tags == [("p", {"data": '{"a": 1}'})]


def test_html_link_shows_link_without_text():
    link = "https://x.y/?a=<b>&c"
    result = htmlfilters.html_link(link=link)
    assert result == "<a href='https://x.y/?a=&lt;b&gt;&amp;c'>https://x.y/?a=&lt;b&gt;&amp;c</a>"
    assert htmlfilters.html_link("Test", "https://x.y") == "<a href='https://x.y'>Test</a>"
    assert htmlfilters.html_link("Test") == "Test"
