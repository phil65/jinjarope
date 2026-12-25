from typing import TYPE_CHECKING

from jinjarope.codetree import get_structure_map


if TYPE_CHECKING:
    import pathlib


SOURCE = """
class Reader:
    @functools.cached_property
    def size(self): ...
    @property
    def name(self): ...
    @name.setter
    def name(self, value): ...
    def __enter__(self): ...
def _helper(): ...
"""

TREE = """\
└── {name} (MODULE)
    ├── Reader (CLASS)
    │   ├── size (METHOD) [@cached_property]
    │   ├── name (PROPERTY) [@property]
    │   └── name (METHOD) [@setter]
    └── _helper (FUNCTION)
"""


class Outer:
    class Inner:
        text = """
at the start of the line
"""

        def method(self): ...


def test_file_names_are_not_filtered(tmp_path: pathlib.Path):
    for name in ("reader.py", "_reader.py", "__init__.py"):
        file = tmp_path / name
        file.write_text(SOURCE)
        assert get_structure_map(file) == TREE.format(name=name)
    tree = get_structure_map(tmp_path / "_reader.py", include_private=False)
    assert tree.splitlines()[0] == "└── _reader.py (MODULE)"
    assert tree.splitlines()[1] == "    └── Reader (CLASS)"
    assert "_helper" not in tree
    assert "__enter__" in get_structure_map(tmp_path / "_reader.py", include_dunder=True)


def test_nested_objects():
    lines = get_structure_map(Outer.Inner, show_line_numbers=True).splitlines()
    assert lines == [
        "└── Inner (MODULE) [L0]",
        "    └── Inner (CLASS) [L1]",
        "        └── method (METHOD) [L6]",
    ]
    assert get_structure_map(Outer.Inner.method).splitlines()[1] == "    └── method (FUNCTION)"
