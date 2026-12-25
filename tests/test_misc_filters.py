import pytest

from jinjarope import envglobals, textfilters, utils


def test_match():
    assert envglobals.match("a", a="hit", b="miss") == "hit"
    assert envglobals.match([1], {list: "list"}, a="x") == "list"
    assert envglobals.match({}, a="x") == ""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("someText", "some_text"),
        ("HTMLParser", "html_parser"),
        ("parseHTML", "parse_html"),
        ("Some Text", "some_text"),
        ("v2Beta", "v2_beta"),
        ("ÉcoleDeÉté", "école_deété"),
        ("caféBar", "café_bar"),
        ("already_snake_Case", "already_snake_Case"),
    ],
)
def test_snake_case(text: str, expected: str):
    assert textfilters.snake_case(text) == expected


def test_resolve_relative_names():
    assert utils.resolve(".text", module="email.mime").__name__ == "email.mime.text"
    assert utils.resolve("..charset", module="email.mime").__name__ == "email.charset"
    assert utils.resolve("...charset.Charset", module="email.mime.text").__name__ == "Charset"
    with pytest.raises(ValueError, match="goes beyond"):
        utils.resolve("...json", module="email.mime")


if __name__ == "__main__":
    pytest.main([__file__])


def test_extract_header_section_with_regex_characters():
    from jinjarope import mdfilters

    md = "## C++ API\nbody\n## Why (not)?\nreason\n## [x\nother"
    assert mdfilters.extract_header_section(md, "C++ API") == "body\n"
    assert mdfilters.extract_header_section(md, "Why (not)?") == "reason\n"
    assert mdfilters.extract_header_section(md, "[x") == "other"
