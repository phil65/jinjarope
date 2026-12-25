import pytest

import jinjarope


def test_rewrite_loader():
    loader = jinjarope.FileSystemLoader("")
    rewrite_loader = jinjarope.RewriteLoader(loader, lambda p, x: x.replace("C", "XXX"))
    env = jinjarope.Environment()
    env.loader = rewrite_loader
    result = env.render_template("tests/testresources/testfile.jinja")
    assert result.startswith("XXX")


def test_rewrite_loader_over_loader_without_filenames():
    seen: list[str] = []

    def rewrite(path: str, text: str) -> str:
        seen.append(path)
        return text.upper()

    loader = jinjarope.RewriteLoader(jinjarope.DictLoader({"a/b.md": "x{{ 1 }}"}), rewrite)
    env = jinjarope.Environment(loader=loader)
    assert env.render_template("a/b.md") == "X1"
    assert seen == ["a/b.md"]


def test_rewrite_loader_lists_templates_of_wrapped_loader():
    inner = jinjarope.DictLoader({"a.md": "x"})
    loader = jinjarope.RewriteLoader(inner, lambda _path, text: text)
    assert loader.list_templates() == ["a.md"]
    assert "a.md" in jinjarope.Environment(loader=loader)


@pytest.mark.parametrize(("result", "expected"), [("", ""), ("new", "new"), (None, "old")])
def test_rewritten_text_can_be_empty(result: str | None, expected: str):
    loader = jinjarope.RewriteLoader(
        jinjarope.DictLoader({"a": "old"}), lambda _path, _text: result
    )
    assert jinjarope.Environment(loader=loader).render_template("a") == expected


if __name__ == "__main__":
    pytest.main([__file__])
