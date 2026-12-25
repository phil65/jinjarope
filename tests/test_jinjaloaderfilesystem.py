"""Tests for JinjaLoaderFileSystem."""

import fsspec  # type: ignore[import-untyped]
import pytest

import jinjarope
from jinjarope import jinjaloaderfilesystem


# Test data
TEMPLATE_DATA = {
    "home.html": "Home",
    "about.html": "About",
    "subfolder/sub.html": "Sub",
    "subfolder/nested/deep.html": "Deep",
}


@pytest.fixture
def env() -> jinjarope.Environment:
    """Create a Jinja environment with test templates."""
    return jinjarope.Environment(loader=jinjarope.DictLoader(TEMPLATE_DATA))


@pytest.fixture
def fs(env: jinjarope.Environment) -> jinjaloaderfilesystem.JinjaLoaderFileSystem:
    """Create a JinjaLoaderFileSystem instance."""
    return jinjaloaderfilesystem.JinjaLoaderFileSystem(env)


def test_protocol(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test protocol attribute."""
    assert fs.protocol == "jinja"
    assert fs.async_impl is True


def test_ls_root(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test listing root directory."""
    assert fs.ls("") == [
        {"name": "subfolder", "type": "directory"},
        {"name": "about.html", "type": "file"},
        {"name": "home.html", "type": "file"},
    ]
    assert fs.ls("", detail=False) == ["subfolder", "about.html", "home.html"]


def test_ls_subdirectory(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test listing subdirectory."""
    assert fs.ls("subfolder/", detail=False) == ["subfolder/nested", "subfolder/sub.html"]
    assert fs.ls("subfolder/", detail=True) == [
        {"name": "subfolder/nested", "type": "directory"},
        {"name": "subfolder/sub.html", "type": "file"},
    ]


def test_ls_nested_directory(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test listing nested directory."""
    assert fs.ls("subfolder/nested/", detail=False) == ["subfolder/nested/deep.html"]
    assert fs.ls("subfolder/nested/", detail=True) == [
        {"name": "subfolder/nested/deep.html", "type": "file"},
    ]


def test_ls_names_without_extension():
    """Only names with something below them are directories."""
    templates = {"a/LICENSE": "1", "a/x.txt": "2", "a/v1.0/y.txt": "3"}
    env = jinjarope.Environment(loader=jinjarope.DictLoader(templates))
    fs = jinjaloaderfilesystem.JinjaLoaderFileSystem(env)
    entries = fs.ls("a")
    assert entries == [
        {"name": "a/LICENSE", "type": "file"},
        {"name": "a/v1.0", "type": "directory"},
        {"name": "a/x.txt", "type": "file"},
    ]
    assert [fs.info(i["name"])["type"] for i in entries] == [i["type"] for i in entries]
    assert fs.find("") == sorted(templates)


def test_recursive_listing(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """`find`, `glob` and `walk` of fsspec descend by the names of `ls`."""
    assert fs.find("") == sorted(TEMPLATE_DATA)
    assert fs.find("subfolder") == ["subfolder/nested/deep.html", "subfolder/sub.html"]
    assert fs.glob("**/*.html") == sorted(TEMPLATE_DATA)
    assert fs.glob("subfolder/*.html") == ["subfolder/sub.html"]
    walked = [(path, dirs, sorted(files)) for path, dirs, files in fs.walk("")]
    assert walked == [
        ("", ["subfolder"], ["about.html", "home.html"]),
        ("subfolder", ["nested"], ["sub.html"]),
        ("subfolder/nested", [], ["deep.html"]),
    ]


def test_cat_single_file(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test reading a single file."""
    assert fs.cat("home.html") == b"Home"
    assert fs.cat("about.html") == b"About"
    assert fs.cat("subfolder/sub.html") == b"Sub"


def test_cat_multiple_files(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test reading multiple files."""
    result = fs.cat(["home.html", "about.html"])
    assert result == {"home.html": b"Home", "about.html": b"About"}


def test_isfile(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test isfile method."""
    assert fs.isfile("home.html") is True
    assert fs.isfile("subfolder/sub.html") is True
    assert fs.isfile("nonexistent.html") is False
    assert fs.isfile("subfolder") is False


def test_isdir(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test isdir method."""
    assert fs.isdir("") is True
    assert fs.isdir("/") is True
    assert fs.isdir(".") is True
    assert fs.isdir("subfolder") is True
    assert fs.isdir("subfolder/nested") is True
    assert fs.isdir("home.html") is False
    assert fs.isdir("nonexistent") is False


async def test_async_operations(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test async operations."""
    assert await fs._cat_file("home.html") == b"Home"
    assert await fs._ls("", detail=True) == fs.ls("", detail=True)
    file = await fs._open_async("home.html")
    assert file.read() == b"Home"


def test_error_cases(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test error cases."""
    with pytest.raises(FileNotFoundError, match="Template not found"):
        fs.cat("nonexistent.html")

    with pytest.raises(FileNotFoundError, match="Directory not found"):
        fs.ls("not-existing-dir")

    # Test with environment having no loader
    empty_fs = jinjaloaderfilesystem.JinjaLoaderFileSystem(jinjarope.Environment())
    with pytest.raises(FileNotFoundError, match="Environment has no loader"):
        empty_fs.ls("no-loader-set")

    with pytest.raises(FileNotFoundError, match="Environment has no loader"):
        empty_fs.open("no-loader-set")


def test_fsspec_integration(env: jinjarope.Environment):
    """Test integration with fsspec."""
    fsspec.register_implementation("jinja", jinjaloaderfilesystem.JinjaLoaderFileSystem)
    fs = fsspec.filesystem("jinja", env=env)
    assert fs.cat("home.html") == b"Home"


def test_exists(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test exists method."""
    assert fs.exists("home.html") is True
    assert fs.exists("subfolder") is True
    assert fs.exists("nonexistent") is False


def test_info(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    """Test info method."""
    file_info = fs.info("home.html")
    assert file_info["type"] == "file"
    assert file_info["size"] == 4  # len("Home")  # noqa: PLR2004

    dir_info = fs.info("subfolder")
    assert dir_info["type"] == "directory"
    assert dir_info["size"] == 0

    with pytest.raises(FileNotFoundError):
        fs.info("nonexistent")


def test_filesystems_of_equal_environments_are_independent():
    envs = [jinjarope.Environment(), jinjarope.Environment()]
    filesystems = [jinjaloaderfilesystem.JinjaLoaderFileSystem(env) for env in envs]
    envs[0].loader = jinjarope.DictLoader({"index.md": "docs"})
    envs[1].loader = jinjarope.DictLoader({"base.html": "theme"})
    assert [fs.find("") for fs in filesystems] == [["index.md"], ["base.html"]]


def test_byte_ranges(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    assert fs.cat_file("home.html", start=1, end=3) == b"om"
    assert fs.cat_file("home.html", start=-2) == b"me"
    assert fs.cat_ranges(["home.html", "about.html"], [0, 1], [2, 3]) == [b"Ho", b"bo"]


def test_cat_with_patterns(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    assert fs.cat("subfolder/*.html") == {"subfolder/sub.html": b"Sub"}
    assert fs.cat(["home.html", "about.html"]) == {"home.html": b"Home", "about.html": b"About"}
    assert len(fs.cat("subfolder", recursive=True, on_error="omit")) == 2  # noqa: PLR2004
    with pytest.raises(FileNotFoundError):
        fs.cat("missing.html")
    with pytest.raises(FileNotFoundError):
        fs.cat("missing/*.html")


def test_cat_with_pattern_characters_in_names():
    env = jinjarope.Environment(loader=jinjarope.DictLoader({"a[1].md": "one", "b?x": "two"}))
    fs = jinjaloaderfilesystem.JinjaLoaderFileSystem(env)
    assert fs.cat("a[1].md") == b"one"
    assert fs.cat("b?x") == b"two"


def test_leading_slash(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    path = "/subfolder/sub.html"
    assert fs.exists(path)
    assert fs.isfile(path)
    assert fs.cat(path) == b"Sub"
    assert fs.info(path)["type"] == "file"
    with fs.open(path) as file:
        assert file.read() == b"Sub"


def test_absolute_paths_of_the_loader(tmp_path):
    file = tmp_path / "a.md"
    file.write_text("text")
    env = jinjarope.Environment(loader=jinjarope.FsSpecProtocolPathLoader())
    fs = jinjaloaderfilesystem.JinjaLoaderFileSystem(env)
    assert fs.cat(file.as_posix()) == b"text"
    assert not fs.exists((tmp_path / "missing.md").as_posix())


def test_ls_of_a_file(fs: jinjaloaderfilesystem.JinjaLoaderFileSystem):
    assert fs.ls("/subfolder/sub.html", detail=False) == ["subfolder/sub.html"]
    (entry,) = fs.ls("home.html")
    assert (entry["name"], entry["type"], entry["size"]) == ("home.html", "file", 4)


def test_files_which_are_no_text(tmp_path):
    (tmp_path / "image.png").write_bytes(b"\x89PNG")
    env = jinjarope.Environment(loader=jinjarope.FileSystemLoader(tmp_path))
    fs = jinjaloaderfilesystem.JinjaLoaderFileSystem(env)
    assert not fs.exists("image.png")


if __name__ == "__main__":
    pytest.main([__file__])
