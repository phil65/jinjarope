"""Template loaders (native, no jinja2 dependency)."""

import errno
from importlib import resources
import os
import pathlib
import types
from typing import TYPE_CHECKING, Any, ClassVar

from jinjarope import engine, inspectfilters, utils


if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence

    from jinjarope.environment import Template


# The operating system's answer to text that can't be a file name (too long, on Windows also
# with characters such as a line break)
_NO_FILE_NAME = {errno.ENAMETOOLONG, errno.EINVAL}


def _split_template_path(template: str) -> list[str]:
    """Split a template path into safe components, rejecting traversal."""
    pieces: list[str] = []
    for piece in template.split("/"):
        if os.path.sep in piece or (os.path.altsep and os.path.altsep in piece) or piece == "..":
            raise engine.TemplateNotFoundError(template)
        if piece and piece != ".":
            pieces.append(piece)
    return pieces


class BaseLoader:
    """Base class for all jinjarope template loaders."""

    ID: ClassVar[str] = ""

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str | None, Callable[[], bool] | None]:
        """Return `(source, filename, uptodate)` for `template`."""
        raise NotImplementedError

    def list_templates(self) -> list[str]:
        """Return a sorted list of all available template names."""
        msg = f"{type(self).__name__} does not support listing templates"
        raise TypeError(msg)

    def __or__(self, other: BaseLoader) -> ChoiceLoader:
        own = self.loaders if isinstance(self, ChoiceLoader) else [self]
        others = other.loaders if isinstance(other, ChoiceLoader) else [other]
        return ChoiceLoader([*own, *others])

    def __getitem__(self, val: str) -> Template:
        """Return a renderable Template object for given template path."""
        from jinjarope.environment import Environment

        return Environment(loader=self).get_template(val)

    def __contains__(self, path: str) -> bool:
        """Check whether given path is loadable by this loader."""
        name = str(path)
        # Not every loader can list its templates: try to load it (by its name as it is
        # and, except for URLs, by the normalized path).
        names = [name] if "://" in name else [name, pathlib.Path(name).as_posix()]
        for candidate in dict.fromkeys(names):
            try:
                self.get_source(None, candidate)
            except engine.TemplateNotFoundError, UnicodeDecodeError, ImportError, TypeError:
                continue  # Import-/TypeError: a URL that needs a missing package or more settings
            except OSError as e:
                if e.errno not in _NO_FILE_NAME:
                    raise
                continue
            return True
        return False

    def __rtruediv__(self, path: str) -> PrefixLoader:
        return self.prefixed_with(path)

    def prefixed_with(self, prefix: str) -> PrefixLoader:
        """Return loader wrapped in a PrefixLoader instance with given prefix.

        Args:
            prefix: The prefix to use
        """
        return PrefixLoader({prefix: self})

    def get_template_source(self, template_path: str) -> str:
        """Return the source for given template path."""
        return self.get_source(None, template_path)[0]


LoaderMixin = BaseLoader


class PrefixLoader(BaseLoader):
    """A loader for prefixing other loaders."""

    ID = "prefix"

    def __init__(self, mapping: Mapping[str, BaseLoader], delimiter: str = "/") -> None:
        self.mapping = dict(mapping)
        self.delimiter = delimiter

    def _iter_loaders(self, template: str) -> Iterator[tuple[BaseLoader, str]]:
        """Loaders for a template name with the rest of it, longest prefix first."""
        for prefix in sorted(self.mapping, key=len, reverse=True):
            start = f"{prefix}{self.delimiter}"
            if template.startswith(start):
                yield self.mapping[prefix], template.removeprefix(start)

    def get_loader(self, template: str) -> tuple[BaseLoader, str]:
        for loader, local_name in self._iter_loaders(template):
            return loader, local_name
        raise engine.TemplateNotFoundError(template)

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str | None, Callable[[], bool] | None]:
        error = None
        for loader, local_name in self._iter_loaders(template):
            try:
                return loader.get_source(environment, local_name)
            except engine.TemplateNotFoundError as e:
                error = error or e
        raise engine.TemplateNotFoundError(template) from error

    def list_templates(self) -> list[str]:
        found = [
            f"{prefix}{self.delimiter}{template}"
            for prefix, loader in self.mapping.items()
            for template in loader.list_templates()
        ]
        return sorted(found)

    def __repr__(self) -> str:
        return utils.get_repr(self, self.mapping)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PrefixLoader):
            return NotImplemented
        return self.mapping == other.mapping and self.delimiter == other.delimiter

    def __hash__(self) -> int:
        return hash((tuple(sorted(self.mapping.items())), self.delimiter))

    def __bool__(self) -> bool:
        return bool(self.mapping)

    def __iter__(self) -> Iterator[str]:
        return iter(self.mapping)


class FunctionLoader(BaseLoader):
    """A loader for loading templates from a function.

    The function takes a template path as parameter and returns either `None`
    (not found), a template string, or a `(text, filename, uptodate_fn)` tuple.
    """

    ID = "function"

    def __init__(
        self,
        load_func: Callable[
            [str],
            str | tuple[str, str | None, Callable[[], bool] | None] | None,
        ],
    ) -> None:
        self.load_func = load_func

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str | None, Callable[[], bool] | None]:
        rv = self.load_func(template)
        if rv is None:
            raise engine.TemplateNotFoundError(template)
        if isinstance(rv, str):
            return rv, None, None
        return rv

    def __repr__(self) -> str:
        return utils.get_repr(self, self.load_func)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FunctionLoader):
            return NotImplemented
        return self.load_func == other.load_func

    def __hash__(self) -> int:
        return hash(self.load_func)


class PackageLoader(BaseLoader):
    """A loader for loading templates from a Python package."""

    ID = "package"

    def __init__(
        self,
        package: str | types.ModuleType,
        package_path: str | None = None,
        encoding: str = "utf-8",
    ) -> None:
        """Instantiate a PackageLoader.

        Supports `ModuleType`s and dotted module paths for the `package` argument.

        Args:
            package: The python package to create a loader for
            package_path: If given, use the given path as the root.
            encoding: The encoding to use for loading templates
        """
        if isinstance(package, types.ModuleType):
            package = package.__name__
        parts = package.split(".")
        path = "/".join(parts[1:])
        if package_path:
            path = (pathlib.Path(path) / package_path).as_posix()
        self.package_name = parts[0]
        self.package_path = path
        self.encoding = encoding

    def _root(self) -> Any:
        root = resources.files(self.package_name)
        for piece in _split_template_path(self.package_path):
            root = root.joinpath(piece)
        return root

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str | None, Callable[[], bool] | None]:
        node = self._root()
        for piece in _split_template_path(template):
            node = node.joinpath(piece)
        if not node.is_file():
            raise engine.TemplateNotFoundError(template)
        source = node.read_text(encoding=self.encoding)
        filename = str(node)
        return source, filename, lambda: True

    def list_templates(self) -> list[str]:
        found: list[str] = []

        def _walk(node: Any, prefix: str) -> None:
            for child in node.iterdir():
                rel = f"{prefix}/{child.name}" if prefix else child.name
                if child.is_dir():
                    _walk(child, rel)
                elif child.is_file():
                    found.append(rel)

        root = self._root()
        if root.is_dir():
            _walk(root, "")
        return sorted(found)

    def __repr__(self) -> str:
        return utils.get_repr(
            self,
            package_name=self.package_name,
            package_path=self.package_path,
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PackageLoader):
            return NotImplemented
        return self.package_name == other.package_name and self.package_path == other.package_path

    def __hash__(self) -> int:
        return hash((self.package_name, self.package_path))


class FileSystemLoader(BaseLoader):
    """A loader to load templates from the file system."""

    ID = "filesystem"

    def __init__(
        self,
        searchpath: str | os.PathLike[str] | Sequence[str | os.PathLike[str]],
        encoding: str = "utf-8",
        followlinks: bool = False,
    ) -> None:
        if isinstance(searchpath, str | os.PathLike):
            self.searchpath = [os.fspath(searchpath)]
        else:
            self.searchpath = [os.fspath(p) for p in searchpath]
        self.encoding = encoding
        self.followlinks = followlinks

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str | None, Callable[[], bool] | None]:
        pieces = _split_template_path(template)
        for searchpath in self.searchpath:
            file_path = pathlib.Path(searchpath).joinpath(*pieces)
            if file_path.is_file():
                contents = file_path.read_text(encoding=self.encoding)
                mtime = file_path.stat().st_mtime

                def uptodate(path: pathlib.Path = file_path, orig_mtime: float = mtime) -> bool:
                    try:
                        return path.stat().st_mtime == orig_mtime
                    except OSError:
                        return False

                return contents, str(file_path), uptodate
        raise engine.TemplateNotFoundError(template)

    def list_templates(self) -> list[str]:
        found: set[str] = set()
        for searchpath in self.searchpath:
            root = pathlib.Path(searchpath or ".")
            for dirpath, _, filenames in os.walk(root, followlinks=self.followlinks):
                for filename in filenames:
                    rel = (pathlib.Path(dirpath) / filename).relative_to(root)
                    found.add(rel.as_posix())
        return sorted(found)

    def __repr__(self) -> str:
        return utils.get_repr(self, searchpath=self.searchpath)

    def __add__(self, other: FileSystemLoader | str | os.PathLike[str]) -> FileSystemLoader:
        ls: list[str] = (
            [os.fspath(other)] if isinstance(other, str | os.PathLike) else other.searchpath
        )
        return FileSystemLoader(
            [*self.searchpath, *ls],
            encoding=self.encoding,
            followlinks=self.followlinks,
        )

    def __bool__(self) -> bool:
        return len(self.searchpath) > 0

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FileSystemLoader):
            return NotImplemented
        return self.searchpath == other.searchpath

    def __hash__(self) -> int:
        return hash(tuple(self.searchpath))


class ChoiceLoader(BaseLoader):
    """A loader which combines multiple other loaders."""

    ID = "choice"

    def __init__(self, loaders: Sequence[BaseLoader]) -> None:
        self.loaders = list(loaders)

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str | None, Callable[[], bool] | None]:
        for loader in self.loaders:
            try:
                return loader.get_source(environment, template)
            except engine.TemplateNotFoundError:
                pass
        raise engine.TemplateNotFoundError(template)

    def list_templates(self) -> list[str]:
        found: set[str] = set()
        for loader in self.loaders:
            found.update(loader.list_templates())
        return sorted(found)

    def __repr__(self) -> str:
        return utils.get_repr(self, loaders=self.loaders)

    def __bool__(self) -> bool:
        return len(self.loaders) > 0

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ChoiceLoader):
            return NotImplemented
        return self.loaders == other.loaders

    def __hash__(self) -> int:
        return hash(tuple(self.loaders))

    def __iter__(self) -> Iterator[BaseLoader]:
        return iter(self.loaders)


class DictLoader(BaseLoader):
    """A loader to load static content from a path->template-str mapping."""

    ID = "dict"

    def __init__(self, mapping: Mapping[str, str]) -> None:
        self.mapping = dict(mapping)

    def get_source(
        self,
        environment: Any,
        template: str,
    ) -> tuple[str, str | None, Callable[[], bool] | None]:
        if template in self.mapping:
            source = self.mapping[template]
            return source, None, lambda: source == self.mapping.get(template)
        raise engine.TemplateNotFoundError(template)

    def list_templates(self) -> list[str]:
        return sorted(self.mapping)

    def __repr__(self) -> str:
        return utils.get_repr(self, mapping=self.mapping)

    def __add__(self, other: Mapping[str, str] | DictLoader) -> DictLoader:
        if isinstance(other, DictLoader):
            mapping = {**self.mapping, **other.mapping}
        else:
            mapping = {**self.mapping, **other}
        return DictLoader(mapping)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DictLoader):
            return NotImplemented
        return self.mapping == other.mapping

    def __hash__(self) -> int:
        return hash(tuple(sorted(self.mapping.items())))


def from_json(
    dct_or_list: dict[str, Any] | list[Any] | BaseLoader | None,
) -> BaseLoader | None:
    """Create a loader based on a json representation.

    Args:
        dct_or_list: A dictionary or list describing loaders.
    """
    from jinjarope import fsspecloaders

    if not dct_or_list:
        return None
    loaders_list: list[BaseLoader] = []
    ls = dct_or_list if isinstance(dct_or_list, list) else [dct_or_list]
    for item in ls:
        match item:
            case BaseLoader():
                loader = item
            case str() if "://" in item:
                loader = fsspecloaders.FsSpecFileSystemLoader(item)
            case str():
                loader = FileSystemLoader(item)
            case types.ModuleType():
                loader = PackageLoader(item)
            case dict():
                dct_copy = item.copy()
                typ = dct_copy.pop("type")
                prefix = dct_copy.pop("prefix", None)
                classes = inspectfilters.iter_subclasses(BaseLoader)
                kls = next((kls for kls in classes if getattr(kls, "ID", None) == typ), None)
                if kls is None:
                    msg = f"Unknown loader type {typ!r}"
                    raise ValueError(msg)
                match typ:  # loaders wrapping other loaders
                    case "prefix":
                        mapping = {k: from_json(v) for k, v in dct_copy["mapping"].items()}
                        dct_copy["mapping"] = mapping
                    case "choice":
                        dct_copy["loaders"] = [from_json(i) for i in dct_copy["loaders"]]
                    case "rewrite":
                        dct_copy["loader"] = from_json(dct_copy["loader"])
                        if isinstance(fn := dct_copy["rewrite_fn"], str):  # a dotted path
                            dct_copy["rewrite_fn"] = utils.resolve(fn)
                loader = kls(**dct_copy)
                if prefix:
                    loader = prefix / loader
            case _:
                raise TypeError(item)
        loaders_list.append(loader)
    match len(loaders_list):
        case 1:
            return loaders_list[0]
        case 0:
            return None
        case _:
            return ChoiceLoader(loaders_list)
