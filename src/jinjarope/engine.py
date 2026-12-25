"""Template engine protocol and error hierarchy.

`jinjarope.Environment` renders with [minijinja](https://github.com/mitsuhiko/minijinja)
(Rust) and implements `TemplateEngine`.
"""

from typing import TYPE_CHECKING, Any, ClassVar, Literal, Protocol, runtime_checkable


if TYPE_CHECKING:
    from collections.abc import Callable
    import contextlib
    import os

    from jinjarope import jinjafile, loaders, undefined as undefined_


type EngineName = Literal["minijinja"]
"""Names of the template engine backends."""

ENGINES: tuple[EngineName, ...] = ("minijinja",)
DEFAULT_ENGINE: EngineName = "minijinja"


class TemplateError(Exception):
    """Base class of the errors raised by template engines."""


class TemplateSyntaxError(TemplateError, SyntaxError):
    """A template could not be parsed (also a `SyntaxError`)."""


class TemplateRenderError(TemplateError, RuntimeError):
    """Rendering a template string failed (also a `RuntimeError`).

    The original exception (an undefined variable, an exception raised by a filter, ...)
    is the `__cause__`.
    """


class TemplateNotFoundError(TemplateError, LookupError):
    """A template name could not be resolved by the loader (also a `LookupError`)."""

    def __init__(self, name: str, message: str | None = None) -> None:
        self.name = name
        super().__init__(message or f"Template {name!r} not found")


class BlockNotFoundError(TemplateError, LookupError):
    """A requested block name does not exist in the template (also a `LookupError`)."""

    def __init__(self, block_name: str, template_name: str) -> None:
        self.block_name = block_name
        self.template_name = template_name
        super().__init__(f"Block {block_name!r} not found in template {template_name!r}")


@runtime_checkable
class TemplateEngine(Protocol):
    """The engine surface: render strings / templates, register filters / tests / globals.

    Filters, tests and globals are plain dicts: add or replace entries at any time,
    the next render sees them. Templates are found by `loader`.
    """

    engine_name: ClassVar[str]
    """Name of the backend (`"minijinja"`)."""
    filters: dict[str, Callable[..., Any]]
    """Filters by name (`{{ x | name }}`)."""
    tests: dict[str, Callable[..., bool]]
    """Tests by name (`{% if x is name %}`)."""
    globals: dict[str, Any]
    """Global variables / functions of all templates."""
    loader: loaders.BaseLoader | None
    """The template loader (`None`: only template strings can be rendered)."""

    def render_string(
        self,
        string: str,
        variables: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> str:
        """Render a template string with given variables."""
        ...

    def render_template(
        self,
        template_name: str,
        variables: dict[str, Any] | None = None,
        block_name: str | None = None,
        parent_template: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Render a template of the loader (or only one block of it)."""
        ...

    def render_condition(
        self,
        string: str,
        variables: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> bool:
        """Render a template string and return whether the result is truthy."""
        ...

    def render_file(
        self,
        file: str | os.PathLike[str],
        variables: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> str:
        """Render a file (local path or fsspec URL) as template string."""
        ...

    def get_source(self, template_name: str) -> str:
        """Return the source of a template of the loader."""
        ...

    def set_undefined(self, value: undefined_.UndefinedStr) -> None:
        """Set the behaviour for undefined variables (`strict`, `silent`, `lax`)."""
        ...

    def load_jinja_file(
        self,
        path: str | os.PathLike[str] | jinjafile.JinjaFile,
        scope_prefix: str = "",
        load_filters: bool = True,
        load_tests: bool = True,
        load_functions: bool = True,
        load_config: bool = True,
        load_loader: bool = True,
    ) -> None:
        """Add the filters / tests / functions (and config, loader) of a JinjaFile."""
        ...

    def add_template(self, file: str | os.PathLike[str]) -> None:
        """Make a file available as template (its path is the template name)."""
        ...

    def add_template_path(self, *path: str | os.PathLike[str]) -> None:
        """Add folders to search templates in."""
        ...

    def with_globals(self, **kwargs: Any) -> contextlib.AbstractContextManager[None]:
        """Set globals temporarily (not thread-safe: changes the shared dict)."""
        ...

    def __contains__(self, template: str | os.PathLike[str]) -> bool:
        """Whether the loader knows given template."""
        ...


def get_engine_class(name: EngineName | str | None = None) -> type[TemplateEngine]:
    """Return the environment class of given backend (default: minijinja).

    Args:
        name: `"minijinja"` (`None`: the default)

    Raises:
        ValueError: Unknown backend name
    """
    match name or DEFAULT_ENGINE:
        case "minijinja":
            from jinjarope.environment import Environment

            return Environment
        case _:
            msg = f"Unknown template engine {name!r} (one of {', '.join(ENGINES)})"
            raise ValueError(msg)


def create_environment(name: EngineName | str | None = None, **kwargs: Any) -> TemplateEngine:
    """Create an environment of given backend (keyword arguments: see `Environment`)."""
    return get_engine_class(name)(**kwargs)
