from typing import TYPE_CHECKING

import pytest

from jinjarope import TemplateNotFoundError, environment, fsspecloaders, loaders


if TYPE_CHECKING:
    import pathlib


def test_fsspec_protocol_loader():
    env = environment.Environment()
    env.loader = fsspecloaders.FsSpecProtocolPathLoader()
    assert env.get_template("file://tests/testresources/testfile.jinja").render()
    assert "file://tests/testresources/testfile.jinja" in env.loader
    assert "file://not_existing.jinja" not in env.loader
    with pytest.raises(TemplateNotFoundError):
        env.get_template("file://tests/testresources/not-existing.jinja")


def test_fsspec_filesystem_loader():
    env = environment.Environment()
    env.loader = fsspecloaders.FsSpecFileSystemLoader("file")
    assert env.get_template("tests/testresources/testfile.jinja").render()
    env.loader = fsspecloaders.FsSpecFileSystemLoader("file://")
    assert env.get_template("tests/testresources/testfile.jinja").render()
    with pytest.raises(TemplateNotFoundError):
        env.get_template("tests/testresources/not-existing.jinja")


def test_fsspec_filesystem_loader_with_dir_prefix():
    env = environment.Environment()
    env.loader = fsspecloaders.FsSpecFileSystemLoader("dir::file://tests/testresources")
    assert env.get_template("testfile.jinja").render()
    with pytest.raises(TemplateNotFoundError):
        env.get_template("not-existing.jinja")


async def test_protocol_loader_async_twice(tmp_path: pathlib.Path):
    (tmp_path / "a.jinja").write_text("hello")
    path = (tmp_path / "a.jinja").as_posix()
    loader = fsspecloaders.FsSpecProtocolPathLoader()
    for _ in range(2):
        src, _name, _uptodate = await loader.get_source_async(None, path)
        assert src == "hello"
    with pytest.raises(TemplateNotFoundError):
        await loader.get_source_async(None, (tmp_path / "missing.jinja").as_posix())


def test_filesystem_loader_uses_url_path(tmp_path: pathlib.Path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "a.jinja").write_text("A")
    (tmp_path / "sub" / "b.jinja").write_text("B")
    loader = fsspecloaders.FsSpecFileSystemLoader(f"file://{tmp_path.as_posix()}")
    env = environment.Environment(loader=loader)
    assert env.get_template("a.jinja").render() == "A"
    assert env.get_template("sub/b.jinja").render() == "B"
    assert sorted(loader.list_templates()) == ["a.jinja", "sub/b.jinja"]
    assert "a.jinja" in loader
    assert "missing.jinja" not in loader
    with pytest.raises(TemplateNotFoundError):
        env.get_template("../outside.jinja")


def test_filesystem_loader_memory_url():
    loader = fsspecloaders.FsSpecFileSystemLoader("memory://jinjarope-test/tpl")
    loader.fs.pipe("x.jinja", b"X")  # written under the URL path
    assert loader.list_templates() == ["x.jinja"]
    assert loader.get_source(None, "x.jinja")[0] == "X"


async def test_filesystem_loader_async(tmp_path: pathlib.Path):
    (tmp_path / "a.jinja").write_text("A")
    loader = fsspecloaders.FsSpecFileSystemLoader(f"file://{tmp_path.as_posix()}")
    src, _name, _uptodate = await loader.get_source_async(None, "a.jinja")
    assert src == "A"
    with pytest.raises(TemplateNotFoundError):
        await loader.get_source_async(None, "missing.jinja")


def test_wrong_encoding_is_not_a_missing_template(tmp_path: pathlib.Path):
    file = tmp_path / "a.md"
    file.write_bytes("Grüße".encode("latin-1"))
    fallback = loaders.DictLoader({"a.md": "fallback", file.as_posix(): "fallback"})
    folder = fsspecloaders.FsSpecFileSystemLoader(tmp_path.as_uri())
    paths = fsspecloaders.FsSpecProtocolPathLoader()
    for loader, name in [(folder, "a.md"), (paths, file.as_posix())]:
        assert name not in loader
        for used in (loader, loader | fallback):
            with pytest.raises(UnicodeDecodeError):
                used.get_source(None, name)


async def test_protocol_loader_async_sees_changes(tmp_path: pathlib.Path):
    file = tmp_path / "a.jinja"
    loader = fsspecloaders.FsSpecProtocolPathLoader()
    for text in ("one", "second"):
        file.write_text(text)
        assert (await loader.get_source_async(None, file.as_posix()))[0] == text


if __name__ == "__main__":
    pytest.main([__file__])


@pytest.mark.parametrize("name", ["src", "src/jinjarope/py.typed/x", "foo://a"])
def test_protocol_loader_unloadable_names_are_not_found(name: str):
    # A directory, a path through a file or an unknown protocol: let the next loader try
    loader = fsspecloaders.FsSpecProtocolPathLoader()
    with pytest.raises(TemplateNotFoundError):
        loader.get_source(None, name)
    assert name not in loader


def test_protocol_loader_in_choice_loader_falls_through():
    import jinjarope

    static = jinjarope.DictLoader({"src": "dict", "foo://a": "fa"})
    env = environment.Environment(loader=fsspecloaders.FsSpecProtocolPathLoader() | static)
    assert env.render_template("src") == "dict"
    assert env.render_template("foo://a") == "fa"


def test_filesystem_loader_path_through_file_is_not_found(tmp_path: pathlib.Path):
    import jinjarope

    (tmp_path / "a").write_text("file")
    loader = fsspecloaders.FsSpecFileSystemLoader(tmp_path.as_uri())
    assert "a" in loader
    assert "a/b" not in loader
    env = environment.Environment(loader=loader | jinjarope.DictLoader({"a/b": "fallback"}))
    assert env.render_template("a/b") == "fallback"


def test_nested_memory_templates_have_relative_names():
    import fsspec

    fs = fsspec.filesystem("memory")
    with fs.open("/nested/listed.jinja", "wb") as stream:
        stream.write(b"nested")
    try:
        loader = fsspecloaders.FsSpecFileSystemLoader(fs)
        assert "nested/listed.jinja" in loader.list_templates()
        assert "pfx/nested/listed.jinja" in ("pfx" / loader).list_templates()
        assert (
            environment.Environment(loader=loader).get_template("nested/listed.jinja").render()
            == "nested"
        )
    finally:
        fs.rm("/nested/listed.jinja")
