import asyncio
import os
import pathlib
from typing import TYPE_CHECKING, Any

import upathtools

from jinjarope import engine, envglobals, loaders as loaders_, utils


if TYPE_CHECKING:
    from collections.abc import Callable

    import fsspec  # type: ignore[import-untyped]


_template_cache: dict[str, str] = {}

# Errors meaning "this name is no readable file" (a directory, a path through a file,
# an unknown protocol): the template is not found, a ChoiceLoader tries the next loader.
_NOT_FOUND_ERRORS = (FileNotFoundError, IsADirectoryError, NotADirectoryError, ValueError)


def _not_found(template: str, error: Exception) -> engine.TemplateNotFoundError:
    """The TemplateNotFoundError for a read error (other permission errors propagate)."""
    # Windows raises PermissionError (not IsADirectoryError) for opening a directory.
    if isinstance(error, PermissionError) and not os.path.isdir(template):  # noqa: PTH112
        raise error
    return engine.TemplateNotFoundError(template)


async def get_template(path: str) -> str:
    # Cache the result, not the coroutine: a coroutine can only be awaited once.
    if path not in _template_cache:
        _template_cache[path] = await upathtools.read_path(path)
    return _template_cache[path]


class FsSpecProtocolPathLoader(loaders_.BaseLoader):
    """A jinja loader for fsspec filesystems.

    This loader allows to access templates from an fsspec protocol path,
    like "github://phil65:mknodes@main/README.md"

    Examples:
        ``` py
        loader = FsSpecProtocolPathLoader()
        env = Environment(loader=loader)
        env.get_template("github://phil65:mknodes@main/docs/icons.jinja").render()
        ```
    """

    ID = "fsspec_protocol_path"

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other)

    def __hash__(self) -> int:
        return hash(type(self))

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str, Callable[[], bool] | None]:
        try:
            src = envglobals.load_file_cached(template)
        except (*_NOT_FOUND_ERRORS, PermissionError) as e:
            raise _not_found(template, e) from e
        path = pathlib.Path(template).as_posix()
        return src, path, lambda: True

    async def get_source_async(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str, Callable[[], bool] | None]:
        try:
            src = await get_template(template)
        except (*_NOT_FOUND_ERRORS, PermissionError) as e:
            raise _not_found(template, e) from e
        path = pathlib.Path(template).as_posix()
        return src, path, lambda: True

    def list_templates(self) -> list[str]:
        return []

    def __contains__(self, path: str) -> bool:
        try:
            self.get_source(None, path)
        except engine.TemplateNotFoundError:
            return False
        else:
            return True

    def __repr__(self) -> str:
        return utils.get_repr(self)


class FsSpecFileSystemLoader(loaders_.BaseLoader):
    """A jinja loader for fsspec filesystems.

    This loader allows to access templates from an fsspec filesystem.

    Template paths are relative to the path of the URL (``file:///templates``,
    ``s3://bucket/prefix``, ``dir::github://...``), or to the filesystem root if
    the URL has no path. Paths escaping that root (``../``) are rejected.
    In order to access templates via protocol path, see `FsSpecProtocolPathLoader`.

    Examples:
        ``` py
        # protocol path
        loader = FsSpecFileSystemLoader("dir::github://phil65:mknodes@main/docs")
        env = Environment(loader=loader)
        env.get_template("icons.jinja").render()

        # protocol and storage options
        loader = FsSpecFileSystemLoader("github", org="phil65", repo="mknodes")
        env = Environment(loader=loader)
        env.get_template("docs/icons.jinja").render()

        # fsspec filesystem
        fs = fsspec.filesystem("github", org="phil65", repo="mknodes")
        loader = FsSpecFileSystemLoader(fs)
        env = Environment(loader=loader)
        env.get_template("docs/icons.jinja").render()
        ```

    """

    ID = "fsspec"

    def __init__(self, fs: fsspec.AbstractFileSystem | str, **kwargs: Any) -> None:
        """Constructor.

        Args:
            fs: Either a protocol path string or an fsspec filesystem instance.
                Also supports "::dir" prefix to set the root path.
            kwargs: Optional storage options for the filesystem.
        """
        import fsspec
        import fsspec.core  # type: ignore[import-untyped]
        from fsspec.implementations.dirfs import DirFileSystem

        super().__init__()
        match fs:
            case str() if "://" in fs:
                self.fs, self.path = fsspec.core.url_to_fs(fs, **kwargs)
            case str():
                self.fs, self.path = fsspec.filesystem(fs, **kwargs), ""
            case _:
                self.fs, self.path = fs, ""
        self.storage_options = kwargs
        # Templates are looked up relative to the URL's path ("dir::" URLs already
        # give a DirFileSystem rooted there).
        if self.path and not isinstance(self.fs, DirFileSystem):
            self.fs = DirFileSystem(path=self.path, fs=self.fs)

    def __repr__(self) -> str:
        return utils.get_repr(self, fs=self.fs)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FsSpecFileSystemLoader):
            return NotImplemented
        return (
            self.storage_options == other.storage_options
            and self.fs == other.fs
            and self.path == other.path
        )

    def __hash__(self) -> int:
        return hash(tuple(sorted(self.storage_options.items()))) + hash(self.fs) + hash(self.path)

    def list_templates(self) -> list[str]:
        return [
            f"{path}{self.fs.sep}{f}" if path else f
            for path, _dirs, files in self.fs.walk(self.fs.root_marker)
            for f in files
        ]

    def __contains__(self, path: str) -> bool:
        try:
            self.get_source(None, path)
        except engine.TemplateNotFoundError:
            return False
        else:
            return True

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str, Callable[[], bool] | None]:
        try:
            with self.fs.open(template) as file:
                src = file.read().decode()  # pyright: ignore
        except (FileNotFoundError, IsADirectoryError, ValueError) as e:
            # DirFileSystem raises ValueError for paths escaping its root.
            raise engine.TemplateNotFoundError(template) from e
        path = pathlib.Path(template).as_posix()
        return src, path, lambda: True

    async def get_source_async(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str, Callable[[], bool] | None]:
        # Most filesystems have no async file API (and an async one in sync mode is
        # bound to fsspec's own loop), so read in a worker thread.
        return await asyncio.to_thread(self.get_source, environment, template)


if __name__ == "__main__":
    from jinjarope import Environment

    loader = FsSpecFileSystemLoader("dir::github://phil65:mknodes@main/docs")
    env = Environment()
    env.loader = loader
    # template = env.get_template("icons.jinja")
    print(env.list_templates())
    # loader = FsSpecProtocolPathLoader()
    # result = loader.get_source(env, "github://phil65:mknodes@main/READMdE.md")
    # print(repr(loader))
