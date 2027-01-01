import re
from typing import TYPE_CHECKING, Any

import pytest

from jinjarope.filetree import DirectoryTree, get_directory_tree


if TYPE_CHECKING:
    import pathlib


def _tree(path: pathlib.Path, **kwargs: Any) -> list[str]:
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


@pytest.fixture
def project(tmp_path: pathlib.Path) -> pathlib.Path:
    folder = tmp_path / "project"
    (folder / "src" / "pkg").mkdir(parents=True)
    (folder / "assets").mkdir()
    (folder / "empty").mkdir()
    for name in ("setup.py", "b.txt", "src/pkg/main.py", "src/data.bin", "assets/a.png"):
        (folder / name).touch()
    return folder


@pytest.mark.parametrize("pattern", [r".*\.py$", re.compile(r".*\.py$")])
def test_include_pattern_finds_files_in_folders(project: pathlib.Path, pattern):
    assert _tree(project, include_pattern=pattern) == [
        "┣━━  src",
        "┃   ┗━━  pkg",
        "┃       ┗━━  main.py",
        "┗━━  setup.py",
    ]


def test_exclude_pattern(project: pathlib.Path):
    assert _tree(project, exclude_pattern="src|.*png") == ["┣━━  b.txt", "┗━━  setup.py"]


def test_folders_at_max_depth_are_not_empty(project: pathlib.Path):
    folders = ["┣━━  assets", "┣━━  src"]
    files = ["┣━━  b.txt", "┗━━  setup.py"]
    assert _tree(project, max_depth=0) == folders + files
    folders.insert(1, "┣━━  empty")
    assert _tree(project, max_depth=0, hide_empty=False) == folders + files
    (project / "b.txt").unlink()
    (project / "setup.py").unlink()
    assert _tree(project, max_depth=0) == ["┣━━  assets", "┗━━  src"]


def test_folders_come_first_in_reverse_order(project: pathlib.Path):
    assert _tree(project, max_depth=0, reverse_sort=True) == [
        "┣━━  src",
        "┣━━  assets",
        "┣━━  setup.py",
        "┗━━  b.txt",
    ]


def test_linked_directories_are_checked_once(tmp_path: pathlib.Path, monkeypatch):
    """Links between directories don't multiply the work."""
    names = [str(i) for i in range(5)]
    for name in names:
        (tmp_path / name).mkdir()
    for name in names:
        for target in names:
            _link(tmp_path / name / f"link{target}", tmp_path / target)
    calls: list[object] = []
    is_empty = DirectoryTree._is_directory_empty_after_filters
    monkeypatch.setattr(
        DirectoryTree,
        "_is_directory_empty_after_filters",
        lambda *args: calls.append(args) or is_empty(*args),
    )
    assert get_directory_tree(tmp_path, max_depth=1).endswith("(empty)")
    assert len(calls) <= len(names) ** 2


def test_environment_uses_jinjarope_get_directory_tree(project: pathlib.Path):
    import jinjarope

    env = jinjarope.Environment()
    assert not env.filters["get_directory_tree"].__module__.startswith("upathtools.")
    rendered = env.render_string(
        "{{ path | get_directory_tree("
        "include_pattern='.*\\.py$', show_icons=False, show_size=False) }}",
        path=project,
    )
    assert rendered.splitlines()[1:] == [
        "┣━━  src",
        "┃   ┗━━  pkg",
        "┃       ┗━━  main.py",
        "┗━━  setup.py",
    ]
