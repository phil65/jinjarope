import pathlib
import sys

import pytest

import jinjarope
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


def test_extract_header_section_with_regex_characters():
    from jinjarope import mdfilters

    md = "## C++ API\nbody\n## Why (not)?\nreason\n## [x\nother"
    assert mdfilters.extract_header_section(md, "C++ API") == "body\n"
    assert mdfilters.extract_header_section(md, "Why (not)?") == "reason\n"
    assert mdfilters.extract_header_section(md, "[x") == "other"


def test_check_output_uses_cwd(tmp_path: pathlib.Path):
    target = tmp_path / "subdir"
    target.mkdir()
    cmd = f'"{sys.executable}" -c "import os; print(os.getcwd())"'
    env = jinjarope.Environment()
    out = env.render_string("{{ cmd | check_output(cwd=d) }}", cmd=cmd, d=target)
    assert pathlib.Path(out).resolve() == target.resolve()


def test_check_output_sequence_call_uses_cwd(tmp_path: pathlib.Path):
    target = tmp_path / "dir with space"
    target.mkdir()
    cmd = [sys.executable, "-c", "import os; print(os.getcwd())"]
    out = envglobals.get_output_from_call(cmd, cwd=target)
    assert out is not None
    assert pathlib.Path(out).resolve() == target.resolve()


def test_check_output_returns_none_on_failure(caplog: pytest.LogCaptureFixture):
    cmd = f'"{sys.executable}" -c "import sys; sys.stderr.write(chr(120)); sys.exit(3)"'
    with caplog.at_level("WARNING"):
        result = envglobals.get_output_from_call(cmd)
    assert result is None
    assert "failed" in caplog.text


def test_check_output_cache_respects_cwd(tmp_path: pathlib.Path):
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    dir_a.mkdir()
    dir_b.mkdir()
    (dir_a / "marker.txt").write_text("from-a", encoding="utf-8")
    (dir_b / "marker.txt").write_text("from-b", encoding="utf-8")
    cmd = [sys.executable, "-c", "print(open('marker.txt').read())"]
    assert envglobals.get_output_from_call(cmd, cwd=dir_a, use_cache=True) == "from-a"
    assert envglobals.get_output_from_call(cmd, cwd=dir_b, use_cache=True) == "from-b"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("A b-c/d.E_1", "a_b_c_d.e_1"),
        ("..a", "a"),
        ("-a", "_a"),
        ("", ""),
        ("日本", "日本"),
        ("Привет, мир", "привет__мир"),
        ("Überblick", "überblick"),
        ("U\u0308berblick", "überblick"),
        ("हिन्दी में", "हिन्दी_में"),
        ("\u2764\ufe0f Hi 1\ufe0f\u20e3", "___hi_1__"),
    ],
)
def test_slugify(text: str, expected: str):
    assert textfilters.slugify(text) == expected


if __name__ == "__main__":
    pytest.main([__file__])
