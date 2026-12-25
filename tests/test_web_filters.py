"""Filters writing JavaScript, CSS, SVG, XML and URLs."""

import json
from urllib.parse import unquote
from xml.etree import ElementTree as ET

import pytest

from jinjarope import htmlfilters


def test_format_js_map_writes_javascript():
    values = {
        "flags": [True, None, {"open": False}],
        "aria-label": "it's",
        "$el": ("a", 1.5),
        "path": object,
        "nan": float("nan"),
        "text": "Grüße\n",
    }
    assert htmlfilters.format_js_map(values).splitlines() == [
        "{",
        '    flags: [true, null, {"open": false}],',
        '    "aria-label": "it\'s",',
        '    $el: ["a", 1.5],',
        f"    path: {json.dumps(str(object))},",
        "    nan: NaN,",
        '    text: "Grüße\\n",',
        "}",
    ]


def test_format_js_map_indents_nested_maps():
    result = htmlfilters.format_js_map({"a": {"b": {"c": 1}}, "d": True}, indent=2)
    expected = "{\n  a: {\n    b: {\n      c: 1,\n    },\n  },\n  d: true,\n}"
    assert result == expected
    assert htmlfilters.format_js_map('{"a": null}', indent=0) == "{\na: null,\n}"


@pytest.mark.parametrize(
    "svg",
    [
        '<svg><path fill="#f00" d="M0 0h9"/></svg>',
        "<svg><path fill='red'/></svg>",
        '<svg width="100%">\n<path/></svg>',
    ],
)
def test_svg_to_data_uri_is_one_css_string(svg: str):
    result = htmlfilters.svg_to_data_uri(svg)
    data = result.removeprefix("url('data:image/svg+xml;charset=utf-8,").removesuffix("')")
    assert not set(data) & set("'\"#\n()")
    assert unquote(data) == svg


@pytest.mark.parametrize(
    ("path", "url", "expected"),
    [
        ("img.png", "a/b/", "../../img.png"),
        ("../img.png", "", "../img.png"),
        ("../img.png", "a/b/", "../../../img.png"),
        ("../../img.png", "index.html", "../../img.png"),
        ("./img.png", "a/b/", "../../img.png"),
        (".", "a/b/", "../.."),
        ("a/other/", "a/b/", "../other/"),
        ("page/#anchor", "a/", "../page/#anchor"),
        ("https://x.y/z", "a/b/", "https://x.y/z"),
        ("#anchor", "a/b/", "#anchor"),
    ],
)
def test_normalize_url_like_mkdocs(path: str, url: str, expected: str):
    assert htmlfilters.normalize_url(path, url) == expected


def test_format_xml_does_not_change_or_remember_elements():
    root = ET.fromstring("<ul><li>one</li></ul>")
    before = ET.tostring(root)
    assert htmlfilters.format_xml(root) == "<ul>\n  <li>one</li>\n</ul>"
    assert ET.tostring(root) == before
    ET.SubElement(root, "li").text = "two"
    assert htmlfilters.format_xml(root) == "<ul>\n  <li>one</li>\n  <li>two</li>\n</ul>"


def _css(rules: dict) -> str:
    return " ".join(htmlfilters.format_css_rule(rules).split())


def test_format_css_rule_keeps_the_order():
    result = _css({"a:link": {"color": "blue"}, "a:hover": {"color": "red"}, "a": {"top": 0}})
    assert result == "a:link { color: blue; } a:hover { color: red; } a { top: 0; }"
    result = _css({"nav": {"a": {"color": "red"}, "top": 0}, "nav a": {"top": 1}})
    assert result == "nav { top: 0; } nav a { color: red; } nav a { top: 1; }"
    assert htmlfilters.format_css_rule({".a": {"b": "c"}, ".e": {}}) == ".a {\n\tb: c;\n}\n\n"


def test_format_css_rule_with_at_rules():
    rules = {"@media print": {"nav": {"display": "none", "a": {"color": "red"}}, "p": {"top": 0}}}
    assert htmlfilters.format_css_rule(rules) == (
        "@media print {\n"
        "\tnav {\n\t\tdisplay: none;\n\t}\n\n"
        "\tnav a {\n\t\tcolor: red;\n\t}\n\n"
        "\tp {\n\t\ttop: 0;\n\t}\n"
        "}\n\n"
    )
    assert _css({"nav": {"@media print": {"top": 0}}}) == "@media print { nav { top: 0; } }"
    assert _css({"@font-face": {"font-family": "x"}}) == "@font-face { font-family: x; }"
    assert _css({"@keyframes k": {"from": {"top": 0}}}) == "@keyframes k { from { top: 0; } }"
    assert _css({"@media print": {"nav": {}}}) == ""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('<?xml version="1.0"?>\n<!DOCTYPE svg PUBLIC "a" "b.dtd">\n<svg/>', "<svg/>"),
        ('<?xml version="1.0"?><svg><?php-x a?><path/></svg>', "<svg><?php-x a?><path/></svg>"),
        (
            '<!DOCTYPE svg PUBLIC "a" [\n\t<!ENTITY ns "http://x">\n\t<!ENTITY b "]">\n]>\n<svg/>',
            "<svg/>",
        ),
    ],
)
def test_clean_svg(text: str, expected: str):
    assert htmlfilters.clean_svg(text) == expected
