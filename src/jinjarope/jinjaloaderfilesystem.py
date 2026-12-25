"""Filesystem implementation for jinja environment templates."""

import contextlib
import glob
import logging
from typing import TYPE_CHECKING, Any, Literal, override

import fsspec  # type: ignore[import-untyped]
from fsspec.implementations import memory  # type: ignore[import-untyped]

from jinjarope import engine


if TYPE_CHECKING:
    from jinjarope.engine import TemplateEngine


logger = logging.getLogger(__name__)


class JinjaLoaderFileSystem(fsspec.AbstractFileSystem):  # type: ignore[misc]
    """A FsSpec Filesystem implementation for jinja environment templates."""

    protocol = "jinja"
    async_impl = True
    # fsspec would share instances of environments which look the same
    cachable = False

    def __init__(self, env: TemplateEngine) -> None:
        """Initialize a JinjaLoader filesystem.

        Args:
            env: The environment of the loaders to get a filesystem for.
        """
        super().__init__()
        self.env = env

    def _get_source(self, path: str) -> str:
        """Return the text of a template (a leading slash is the root of the loader)."""
        if not self.env.loader:
            msg = "Environment has no loader"
            raise FileNotFoundError(msg)
        # Some loaders know absolute paths, so look for the name as it is first.
        for name in dict.fromkeys([path, path.lstrip("/")]):
            with contextlib.suppress(engine.TemplateNotFoundError):
                return self.env.loader.get_source(self.env, name)[0]
        msg = f"Template not found: {path}"
        raise FileNotFoundError(msg)

    @override
    def isdir(self, path: str) -> bool:
        """Check if path is a directory.

        Args:
            path: Path to check

        Returns:
            True if path is a directory
        """
        from upath import UPath

        if not self.env.loader:
            return False

        clean_path = UPath(path).as_posix().strip("/")
        if clean_path in {"", "/", "."}:
            return True

        templates = self.env.loader.list_templates()
        return any(template.startswith(f"{clean_path}/") for template in templates)

    @override
    def isfile(self, path: str) -> bool:
        """Check if path is a file.

        Args:
            path: Path to check

        Returns:
            True if path is a file
        """
        try:
            self._get_source(path)
        except FileNotFoundError, UnicodeDecodeError:
            return False
        else:
            return True

    @override
    def cat_file(
        self,
        path: str,
        start: int | None = None,
        end: int | None = None,
        **kwargs: Any,
    ) -> bytes:
        """Get contents of file as bytes.

        Args:
            path: Path to file
            start: First byte of the returned range
            end: End of the returned range
            **kwargs: Additional arguments (unused)

        Returns:
            File contents as bytes

        Raises:
            FileNotFoundError: If template not found or env has no loader
        """
        return self._get_source(path).encode()[start:end]

    @override
    def cat(
        self,
        path: str | list[str],
        recursive: bool = False,
        on_error: Literal["raise", "omit", "return"] = "raise",
        **kwargs: Any,
    ) -> Any:
        """Get contents of file(s).

        Args:
            path: Path or list of paths, may contain glob patterns
            recursive: Whether to return all files of a directory
            on_error: What to do with files which can't be read (if there are several)
            **kwargs: Additional arguments

        Returns:
            File contents as bytes or dict of path -> contents
        """
        # The names of templates can contain characters of glob patterns, too.
        is_name = isinstance(path, str) and (not glob.has_magic(path) or self.isfile(path))
        if is_name and not recursive:
            return self.cat_file(path, **kwargs)
        return super().cat(path, recursive=recursive, on_error=on_error, **kwargs)

    async def _cat_file(
        self,
        path: str,
        start: int | None = None,
        end: int | None = None,
        **kwargs: Any,
    ) -> bytes:
        """Async implementation of cat_file.

        Args:
            path: Path to file
            start: First byte of the returned range
            end: End of the returned range
            **kwargs: Additional arguments

        Returns:
            File contents as bytes
        """
        return self.cat_file(path, start=start, end=end, **kwargs)

    @override
    def ls(self, path: str, detail: bool = True, **kwargs: Any) -> list[dict[str, str]] | list[str]:
        """List contents of path.

        Args:
            path: The path to list (a file gives its own entry)
            detail: If True, return a list of dictionaries, else return a list of paths
                    (relative to the root, not to the listed directory)
            **kwargs: Additional arguments (unused)

        Returns:
            List of paths or file details

        Raises:
            FileNotFoundError: If path doesn't exist or env has no loader
        """
        from upath import UPath

        if not self.env.loader:
            msg = "Environment has no loader"
            raise FileNotFoundError(msg)

        templates = self.env.loader.list_templates()
        clean_path = UPath(path).as_posix().strip("/")

        if clean_path in {"", "/", "."}:
            return self._list_root(templates, detail)
        return self._list_subdirectory(templates, clean_path, detail)

    def _list_root(self, templates: list[str], detail: bool) -> list[dict[str, str]] | list[str]:
        """List contents of root directory."""
        root_files = [path for path in templates if "/" not in path]
        root_dirs = {
            path.split("/")[0] for path in templates if "/" in path and path not in root_files
        }

        if detail:
            file_entries = [{"name": path, "type": "file"} for path in root_files]
            dir_entries = [{"name": path, "type": "directory"} for path in root_dirs]
            return dir_entries + file_entries
        return list(root_dirs) + root_files

    def _list_subdirectory(
        self, templates: list[str], path: str, detail: bool
    ) -> list[dict[str, str]] | list[str]:
        """List contents of a subdirectory."""
        # Get all templates that start with the path
        relevant_templates = [template for template in templates if template.startswith(f"{path}/")]

        if not relevant_templates:
            if self.isfile(path):
                return [self.info(path)] if detail else [path]
            msg = f"Directory not found: {path}"
            raise FileNotFoundError(msg)

        # Get immediate children only
        items: set[str] = set()
        for template in relevant_templates:
            # Remove the path prefix and split the remaining path
            relative_path = template[len(f"{path}/") :].split("/", 1)[0]
            items.add(f"{path}/{relative_path}")

        # Sort for consistent ordering
        sorted_items = sorted(items)

        if detail:
            return [
                {
                    "name": item,
                    # If it appears in the full paths with something after it, it's a directory
                    "type": "directory"
                    if any(t.startswith(f"{item}/") for t in relevant_templates)
                    else "file",
                }
                for item in sorted_items
            ]
        return list(sorted_items)

    async def _ls(
        self, path: str, detail: bool = True, **kwargs: Any
    ) -> list[dict[str, str]] | list[str]:
        """Async implementation of ls."""
        return self.ls(path, detail=detail, **kwargs)

    @override
    def _open(
        self,
        path: str,
        mode: Literal["rb", "wb", "ab"] = "rb",
        block_size: int | None = None,
        autocommit: bool = True,
        cache_options: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> memory.MemoryFile:
        """Open a file."""
        return memory.MemoryFile(fs=self, path=path, data=self._get_source(path).encode())

    async def _open_async(
        self,
        path: str,
        mode: Literal["rb", "wb", "ab"] = "rb",
        block_size: int | None = None,
        autocommit: bool = True,
        cache_options: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> memory.MemoryFile:
        """Async implementation of _open."""
        return self._open(
            path,
            mode=mode,
            block_size=block_size,
            autocommit=autocommit,
            cache_options=cache_options,
            **kwargs,
        )

    @override
    def exists(self, path: str, **_kwargs: Any) -> bool:
        """Check if path exists.

        Args:
            path: Path to check

        Returns:
            True if path exists as a file or directory
        """
        return self.isfile(path) or self.isdir(path)

    @override
    def info(self, path: str, **kwargs: Any) -> dict[str, Any]:
        """Get info about a path.

        Args:
            path: Path to get info for
            **kwargs: Additional arguments (unused)

        Returns:
            Dictionary of path information

        Raises:
            FileNotFoundError: If path doesn't exist
        """
        if self.isfile(path):
            content = self.cat_file(path)
            return {
                "name": path,
                "size": len(content),
                "type": "file",
                "created": None,  # Jinja doesn't track these
                "modified": None,
            }
        if self.isdir(path):
            return {
                "name": path,
                "size": 0,
                "type": "directory",
                "created": None,
                "modified": None,
            }

        msg = f"Path not found: {path}"
        raise FileNotFoundError(msg)


if __name__ == "__main__":
    from jinjarope import Environment, loaders

    fsspec.register_implementation("jinja", JinjaLoaderFileSystem)
    template_env = Environment(loader=loaders.PackageLoader("jinjarope"))
    filesystem = fsspec.filesystem("jinja", env=template_env)
    print(filesystem.ls(""))
