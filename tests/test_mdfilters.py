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
