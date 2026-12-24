from typing import TYPE_CHECKING

import pytest

from jinjarope.filetree import get_directory_tree


if TYPE_CHECKING:
    import pathlib


def _tree(path: pathlib.Path, **kwargs: bool) -> list[str]:
    text = get_directory_tree(path, show_icons=False, show_size=False, **kwargs)
    return text.splitlines()[1:]


def _link(link: pathlib.Path, target: pathlib.Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("Can't create symlinks")


@pytest.mark.parametrize("hide_empty", [True, False])
def test_links_to_parent_directories_are_not_followed(tmp_path: pathlib.Path, hide_empty: bool):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "f.txt").touch()
    for name in ("loop1", "loop2"):
        _link(sub / name, tmp_path)
    _link(tmp_path / "self", tmp_path)
    assert _tree(tmp_path, hide_empty=hide_empty) == [
        "┣━━  self",
        "┗━━  sub",
        "    ┣━━  loop1",
        "    ┣━━  loop2",
        "    ┗━━  f.txt",
    ]


def test_other_links_are_followed(tmp_path: pathlib.Path):
    target = tmp_path / "a"
    target.mkdir()
    (target / "f.txt").touch()
    _link(tmp_path / "b", target)
    assert _tree(tmp_path) == ["┣━━  a", "┃   ┗━━  f.txt", "┗━━  b", "    ┗━━  f.txt"]


def test_directory_containing_only_a_loop_is_empty(tmp_path: pathlib.Path):
    (tmp_path / "f.txt").touch()
    sub = tmp_path / "sub"
    sub.mkdir()
    _link(sub / "loop", sub)
    assert _tree(tmp_path) == ["┗━━  f.txt"]
    assert _tree(tmp_path, hide_empty=False) == ["┣━━  sub", "┃   ┗━━  loop", "┗━━  f.txt"]
