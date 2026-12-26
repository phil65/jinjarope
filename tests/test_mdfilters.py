import pytest

from jinjarope import mdfilters


CODE = """# Setup
text
```sh
# install
pip
```
rest
~~~~ toml
# Usage
~~~
# still code
~~~~
end
# Usage
real
"""


def test_extract_header_section_ignores_code_blocks():
    section = mdfilters.extract_header_section(CODE, "Setup")
    assert section == CODE.removeprefix("# Setup\n").removesuffix("# Usage\nreal\n")
    assert mdfilters.extract_header_section(CODE, "Usage") == "real\n"
    assert mdfilters.extract_header_section(CODE, "install") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("# A\r\ntext\r\n# B\r\n", "text\r\n"),
        ("# A #\ntext\n## B ##\n", "text\n## B ##\n"),
        ("## A  \ntext\n", "text\n"),
        ("#  A\t##  \r\ntext", "text"),
        ("# A#\ntext\n", None),
        ("# A B\ntext\n", None),
        ("# A", ""),
    ],
)
def test_extract_header_section_header_forms(text: str, expected: str | None):
    assert mdfilters.extract_header_section(text, "A") == expected


def test_extract_header_section_name_with_hash():
    assert mdfilters.extract_header_section("# C#\ntext", "C#") == "text"


def test_shift_header_levels_ignores_code_blocks():
    expected = CODE.replace("# Setup", "## Setup").replace("# Usage\nreal", "## Usage\nreal")
    assert mdfilters.shift_header_levels(CODE, 1) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("```a```\n# T", "```a```\n## T"),  # inline code
        ("``\n# T\n``", "``\n## T\n``"),
        ("    ```\n# T", "    ```\n## T"),  # indented code
        ("  ```py\n# c\n  ```\n# T", "  ```py\n# c\n  ```\n## T"),
        ("```\n# c\n`````\n# T", "```\n# c\n`````\n## T"),
        ("```\n# c\n``` x\n# c\n```\n# T", "```\n# c\n``` x\n# c\n```\n## T"),
        ("```\r\n# c\r\n```\r\n# T\r\n", "```\r\n# c\r\n```\r\n## T\r\n"),
        ("# T\n```\n# c", "## T\n```\n# c"),  # not closed: up to the end
        ("```\n```\n# T", "```\n```\n## T"),
    ],
)
def test_code_block_detection(text: str, expected: str):
    assert mdfilters.shift_header_levels(text, 1) == expected


@pytest.mark.parametrize(
    "item",
    [
        "1. ```sh\n   pip install x\n   ```\n2. done",  # on the line of the marker
        "- ~~~\n  # code\n  ~~~",
        "- text\n\n  ```sh\n  # code\n",  # ends with the item
        "-\t```\n\t# code\n\t```",
        "* a\n  1. ```sh\n     x\n     ```\n  2. b",
        "- a\n\n  ```\n  # code\n  ```\n\n- ```\n  # code",
    ],
)
def test_code_blocks_in_list_items(item: str):
    text = f"# Install\n\n{item}\n\n## Usage\n\n```\n# code\n```\n\n# API\nfoo\n"
    expected = f"## Install\n\n{item}\n\n### Usage\n\n```\n# code\n```\n\n## API\nfoo\n"
    assert mdfilters.shift_header_levels(text, 1) == expected
    assert mdfilters.extract_header_section(text, "Usage") == "\n```\n# code\n```\n\n"
    assert mdfilters.extract_header_section(text, "API") == "foo\n"


def test_code_block_after_a_list():
    text = "- a\n\n```\n# code\n- b\n```\n# T"
    assert mdfilters.shift_header_levels(text, 1) == "- a\n\n```\n# code\n- b\n```\n## T"


@pytest.mark.parametrize(
    ("text", "shift", "expected"),
    [
        ("# A\nx\n### B", 2, "### A\nx\n##### B"),
        ("### A", -1, "## A"),
        ("##### A\n###### B", 1, "###### A\n###### B"),
        ("# A\n## B\n### C", -1, "# A\n# B\n## C"),
        ("## A", -3, "# A"),
        ("# A", 10, "###### A"),
        ("####### no header\n#no header", 1, "####### no header\n#no header"),
    ],
)
def test_shift_header_levels(text: str, shift: int, expected: str):
    assert mdfilters.shift_header_levels(text, shift) == expected


def test_md_style_keeps_markup_outside_of_code():
    assert mdfilters.md_style("x", bold=True, code=True) == "**`x`**"
    result = mdfilters.md_style("x", size=3, italic=True, code=True)
    assert result == "*<font size='3'>`x`</font>*"


@pytest.mark.parametrize(
    ("tooltip", "title"),
    [("it is", "'it is'"), ("it's", '"it\'s"'), ('"it\'s"', '"&quot;it\'s&quot;"')],
)
def test_md_link_tooltip_with_quotes(tooltip: str, title: str):
    assert mdfilters.md_link("Docs", "https://x.y", tooltip) == f"[Docs](https://x.y {title})"


def test_md_style_keeps_attribute_values():
    size, align = "3' id='x", "left' id='x"
    result = mdfilters.md_style("Text", size=size, align=align)  # ty: ignore[invalid-argument-type]
    assert "id='x" not in result
    assert result.count("id=&#x27;x") == 2  # noqa: PLR2004
