"""minijinja-backed Environment for jinjarope.

`Environment` renders with [minijinja](https://github.com/mitsuhiko/minijinja)
(Rust) and implements `jinjarope.engine.TemplateEngine`: filters / tests / globals
(including `pass_context` / `pass_environment` / `pass_eval_context` callables),
jinjarope loaders, JinjaFiles and plugin entry points.
"""

import enum
import logging
import re
import threading
import types
from typing import TYPE_CHECKING, Any, ClassVar, Literal
import weakref

import minijinja

from jinjarope import compat, engine, envbase, envconfig, loaders, undefined as undefined_, utils
from jinjarope.engine import BlockNotFoundError


if TYPE_CHECKING:
    from collections.abc import Callable
    import os


logger = logging.getLogger(__name__)

_SYNTAX_ATTRS = (
    "block_start_string",
    "block_end_string",
    "variable_start_string",
    "variable_end_string",
    "comment_start_string",
    "comment_end_string",
    "line_statement_prefix",
    "line_comment_prefix",
    "trim_blocks",
    "lstrip_blocks",
    "keep_trailing_newline",
)

_PLAIN_CALLABLES = (
    types.FunctionType,
    types.BuiltinFunctionType,
    types.MethodType,
    types.BuiltinMethodType,
)

# The name minijinja gives template strings.
_STRING_NAME = "<string>"


class _PassArg(enum.Enum):
    NONE = enum.auto()
    CONTEXT = enum.auto()
    EVAL_CONTEXT = enum.auto()
    ENVIRONMENT = enum.auto()


def _get_pass_arg(fn: Any) -> _PassArg:
    """Return which pass argument (`pass_context` & co.) a callable wants."""
    match getattr(fn, "jinja_pass_arg", None):
        case None:
            return _PassArg.NONE
        case arg:
            return _PassArg[arg.name.upper()]


class StateContext:
    """Context object passed to `pass_context` callables.

    Provides `name`, `environment`, `eval_ctx`, `get()`, `resolve()`, `[]`, `in`.
    Lookups see template variables, render variables and globals. minijinja's lookup
    returns `None` for undefined names, so a variable set to `None` counts as missing.
    """

    __slots__ = ("_state", "environment")

    def __init__(self, state: Any, environment: Environment) -> None:
        self._state = state
        self.environment = environment

    def __repr__(self) -> str:
        return "Context()"

    @property
    def name(self) -> str | None:
        """Name of the rendered template (`None` for template strings)."""
        name = self._state.name
        return None if name == _STRING_NAME else name

    @property
    def eval_ctx(self) -> EvalContext:
        return EvalContext(self.environment, autoescape=bool(self._state.auto_escape))

    def get(self, key: str, default: Any = None) -> Any:
        value = self._state.lookup(key)
        return default if value is None else value

    def resolve(self, key: str) -> Any:
        return self._state.lookup(key)

    def __getitem__(self, key: str) -> Any:
        value = self._state.lookup(key)
        if value is None:
            raise KeyError(key)
        return value

    def __contains__(self, key: str) -> bool:
        return self._state.lookup(key) is not None


class EvalContext:
    """Eval context object passed to `pass_eval_context` callables."""

    __slots__ = ("autoescape", "environment")
    volatile = False

    def __init__(self, environment: Environment, autoescape: bool = False) -> None:
        self.environment = environment
        self.autoescape = autoescape


class Template:
    """Lightweight handle for a loaded template or compiled template string."""

    __slots__ = ("env", "name", "source")

    def __init__(
        self,
        env: Environment,
        *,
        name: str | None = None,
        source: str | None = None,
    ) -> None:
        self.env = env
        self.name = name
        self.source = source

    def render(self, variables: dict[str, Any] | None = None, /, **kwargs: Any) -> str:
        """Render the template with the given variables."""
        if self.name is not None:
            return self.env.render_template(self.name, variables, **kwargs)
        assert self.source is not None
        return self.env.render_string(self.source, variables, **kwargs)

    def __repr__(self) -> str:
        return utils.get_repr(self, name=self.name)


class _PassArgAdapter:
    """Callable for minijinja which passes the requested context/environment argument.

    The kind of pass argument is looked up on the first call, so lazy filters
    (`jinjafile.LazyCallable`) don't get imported when they are registered.
    minijinja holds these objects, so they only have a weak reference to the environment.
    """

    __slots__ = ("_env_ref", "_kind", "fn")
    __minijinja_pass_state__ = True

    def __init__(self, fn: Callable[..., Any], env: Environment) -> None:
        self.fn = fn
        self._env_ref = weakref.ref(env)
        self._kind: _PassArg | None = None

    @property
    def _env(self) -> Environment:
        env = self._env_ref()
        assert env is not None  # it is rendering
        return env

    def __call__(self, state: Any, /, *args: Any, **kwargs: Any) -> Any:
        if (kind := self._kind) is None:
            kind = self._kind = _get_pass_arg(self.fn)
        match kind:
            case _PassArg.NONE:
                return self.fn(*args, **kwargs)
            case _PassArg.ENVIRONMENT:
                return self.fn(self._env, *args, **kwargs)
            case _PassArg.CONTEXT:
                return self.fn(StateContext(state, self._env), *args, **kwargs)
            case _PassArg.EVAL_CONTEXT:
                return self.fn(
                    EvalContext(self._env, autoescape=bool(state.auto_escape)),
                    *args,
                    **kwargs,
                )

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.fn!r})"


def _weak(method: Callable[[Any], Any]) -> Callable[[Any], Any]:
    """Return a function calling a bound method without keeping its object alive."""
    ref = weakref.WeakMethod(method)

    def call(arg: Any) -> Any:
        bound = ref()
        assert bound is not None  # only called while the environment is used
        return bound(arg)

    return call


class _Registry:
    """Pushes one namespace (filters, tests or globals) to the minijinja environment.

    The Python dict is the source of truth; before a render, changed entries get
    (re-)registered and removed ones unregistered (compared by identity).
    """

    __slots__ = ("_adapt", "_add", "_pushed", "_remove", "callables")

    def __init__(
        self,
        add: Callable[[str, Any], None],
        remove: Callable[[str], None],
        adapt: Callable[[Any], Any],
    ) -> None:
        self._add = add
        self._remove = remove
        self._adapt = adapt
        self._pushed: dict[str, Any] = {}
        self.callables: dict[str, Any] = {}
        """Registered callables by name (what minijinja got: adapted if needed)."""

    def sync(self, current: dict[str, Any]) -> bool:
        """Push changes, return whether there were any."""
        pushed = self._pushed
        changed = False
        for name, value in current.items():
            if pushed.get(name, pushed) is not value:
                adapted = self._adapt(value)
                self._add(name, adapted)
                pushed[name] = value
                if callable(value):
                    self.callables[name] = adapted
                else:
                    self.callables.pop(name, None)
                changed = True
        if len(pushed) > len(current):
            for name in [k for k in pushed if k not in current]:
                self._remove(name)
                del pushed[name]
                self.callables.pop(name, None)
            changed = True
        return changed


class Environment(envbase.EnvironmentBase):
    """A jinjarope template environment powered by minijinja."""

    engine_name: ClassVar[str] = "minijinja"

    def __init__(
        self,
        *,
        undefined: undefined_.UndefinedStr = "strict",
        trim_blocks: bool = True,
        auto_reload: bool = False,
        loader: (
            loaders.BaseLoader
            | list[loaders.BaseLoader]
            | dict[str, Any]
            | list[dict[str, Any]]
            | None
        ) = None,
        block_start_string: str = "{%",
        block_end_string: str = "%}",
        variable_start_string: str = "{{",
        variable_end_string: str = "}}",
        comment_start_string: str = "{#",
        comment_end_string: str = "#}",
        line_statement_prefix: str | None = None,
        line_comment_prefix: str | None = None,
        lstrip_blocks: bool = False,
        newline_sequence: Literal["\n", "\r\n", "\r"] = "\n",
        keep_trailing_newline: bool = False,
        finalize: Callable[..., Any] | None = None,
        autoescape: bool | Callable[[str | None], bool] = False,
    ) -> None:
        """Create a jinjarope Environment backed by minijinja."""
        if isinstance(loader, dict | list):
            loader = loaders.from_json(loader)
        self.filters: dict[str, Callable[..., Any]] = dict(compat.COMPAT_FILTERS)
        self.tests: dict[str, Callable[..., bool]] = dict(compat.COMPAT_TESTS)
        self.globals: dict[str, Any] = dict(compat.COMPAT_GLOBALS)
        self._extra_files: dict[str, str] = {}
        self._extra_paths: set[str] = set()
        self._lock = threading.Lock()
        self._native = minijinja.Environment(
            trim_blocks=trim_blocks,
            lstrip_blocks=lstrip_blocks,
            keep_trailing_newline=keep_trailing_newline,
            block_start_string=block_start_string,
            block_end_string=block_end_string,
            variable_start_string=variable_start_string,
            variable_end_string=variable_end_string,
            comment_start_string=comment_start_string,
            comment_end_string=comment_end_string,
            line_statement_prefix=line_statement_prefix,
            line_comment_prefix=line_comment_prefix,
            reload_before_render=auto_reload,
        )
        # minijinja's references are invisible for Python's garbage collector: a strong one
        # to this environment would keep it alive forever.
        self._native.loader = _weak(self._load_source)
        if finalize is not None:
            self._native.finalizer = finalize
        if callable(autoescape):
            # Like Jinja2, the callable gets `None` for template strings
            # (minijinja names them "<string>").
            self._native.auto_escape_callback = lambda name: autoescape(
                None if name == _STRING_NAME else name
            )
        elif autoescape:
            self._native.auto_escape_callback = lambda _name: True
        self._autoescape = autoescape
        self.newline_sequence = newline_sequence
        self._check_newline_sequence(newline_sequence)
        self._loader: loaders.BaseLoader | None = loader
        self._undefined: undefined_.UndefinedStr = "strict"
        native = self._native
        adapt = _weak(self._adapt)
        self._registries = (
            ("filters", _Registry(native.add_filter, native.remove_filter, adapt)),
            ("tests", _Registry(native.add_test, native.remove_test, adapt)),
            ("globals", _Registry(native.add_global, native.remove_global, adapt)),
        )
        self.set_undefined(undefined)
        self._install_defaults()

    def __repr__(self) -> str:
        cfg = self.get_config()
        values = utils.get_dataclass_nondefault_values(cfg)
        values.pop("engine", None)
        return utils.get_repr(self, **values)

    def __getattr__(self, name: str) -> Any:
        # syntax / whitespace settings live on the minijinja environment
        if name in _SYNTAX_ATTRS:
            return getattr(self._native, name)
        msg = f"{type(self).__name__!r} object has no attribute {name!r}"
        raise AttributeError(msg)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in _SYNTAX_ATTRS:
            setattr(self._native, name, value)
            self._native.clear_templates()  # compiled with the previous settings
        else:
            old, globals_ = vars(self).get(name), vars(self).get("globals", {})
            if name in {"filters", "tests"} and globals_.get(name) is old is not None:
                globals_[name] = value  # the global of this name
            super().__setattr__(name, value)

    def __contains__(self, template: str | os.PathLike[str]) -> bool:
        """Check whether the loader knows given template."""
        return self.loader is not None and str(template) in self.loader

    def __getitem__(self, val: str) -> Template:
        """Return a template handle by name."""
        return self.get_template(val)

    @property
    def auto_reload(self) -> bool:
        """Whether templates are reloaded before rendering."""
        return bool(self._native.reload_before_render)

    @auto_reload.setter
    def auto_reload(self, value: bool) -> None:
        self._native.reload_before_render = value

    @property
    def loader(self) -> loaders.BaseLoader | None:
        """The template loader."""
        return self._loader

    @loader.setter
    def loader(self, value: loaders.BaseLoader | None) -> None:
        self._loader = value
        self._extra_files = {}
        self._extra_paths = set()
        self._loader_changed()

    @property
    def undefined(self) -> undefined_.UndefinedStr:
        """The jinjarope undefined mode (`strict`, `silent`, `lax`)."""
        return self._undefined

    @property
    def undefined_behavior(self) -> undefined_.MiniJinjaUndefined:
        """The undefined behaviour of minijinja (`strict`, `lenient`, `chainable`)."""
        return self._native.undefined_behavior  # type: ignore[return-value]

    def set_undefined(self, value: undefined_.UndefinedStr) -> None:
        """Set the undefined behaviour for the environment.

        Args:
            value: `strict`, `silent` (minijinja: lenient) or `lax` (chainable)

        Raises:
            ValueError: Unsupported undefined mode
        """
        behavior = undefined_.UNDEFINED_BEHAVIOR.get(value)
        if behavior is None:
            msg = f"Undefined behaviour {value!r} is not supported by minijinja"
            raise ValueError(msg)
        self._undefined = value
        self._native.undefined_behavior = behavior

    def _check_newline_sequence(self, value: str) -> None:
        if value != "\n":
            msg = f"newline_sequence {value!r} is not supported by minijinja (only '\\n')"
            raise ValueError(msg)

    def _apply_envconfig(self, cfg: envconfig.EnvConfig) -> None:
        for attr in _SYNTAX_ATTRS:
            setattr(self._native, attr, getattr(cfg, attr))
        self._native.clear_templates()  # compiled with the previous settings
        self._check_newline_sequence(cfg.newline_sequence)
        self.set_undefined(cfg.undefined)

    def _adapt(self, value: Any) -> Any:
        """Return what minijinja gets registered for a filter / test / global."""
        if isinstance(value, _PLAIN_CALLABLES):
            # cheap and safe to inspect now
            if getattr(value, "jinja_pass_arg", None) is None:
                return value
            return _PassArgAdapter(value, self)
        if callable(value) and not isinstance(value, type):
            # Other callables (lazy filters, proxies of plugins, partials) may import
            # their target on attribute access: look at them on the first call.
            return _PassArgAdapter(value, self)
        return value

    def _load_source(self, name: str) -> str | None:
        """Minijinja loader callback: ask the jinjarope loader."""
        if self._loader is None:
            return None
        try:
            return self._loader.get_source(self, name)[0]
        except engine.TemplateNotFoundError:
            return None

    def _sync(self) -> dict[str, Any]:
        """Push changed filters / tests / globals to minijinja (before each render).

        Returns the render context for the globals: minijinja turns callable globals into
        functions which can be called, but are no values (`{{ zip | list_baseclasses }}`
        would get a string), so they get passed as render variables as well.
        """
        with self._lock:
            for name, registry in self._registries:
                registry.sync(getattr(self, name))
            return dict(self._registries[2][1].callables)

    def _is_escaped(self, template_name: str | None) -> bool:
        setting = self._autoescape
        return bool(setting(template_name) if callable(setting) else setting)

    def _loader_changed(self) -> None:
        # minijinja caches loaded templates: a changed loader may resolve names differently
        self._native.clear_templates()

    def list_templates(self) -> list[str]:
        """Return all template names known to the loader."""
        if self._loader is None:
            return []
        return self._loader.list_templates()

    def get_template(self, name: str) -> Template:
        """Return a Template handle for `name`, raising TemplateNotFoundError if missing."""
        self.get_source(name)
        return Template(self, name=name)

    def from_string(self, source: str) -> Template:
        """Return a Template handle for an inline template string."""
        return Template(self, source=source)

    def inherit_from(self, env: Environment) -> None:
        """Copy filters, tests, globals, loader and syntax settings from another environment.

        Items bound to the other environment (e.g. the `render_string` filter) are not
        copied: they keep using this environment.
        """
        own = (self.filters, self.tests, self.globals)
        inherited = (env.filters, env.tests, env.globals)
        for items, new, bound in zip(own, inherited, env._get_bound_items()):
            items.update({k: v for k, v in new.items() if k not in bound or v != bound[k]})
        self.loader = env.loader
        self._apply_envconfig(env.get_config())

    def render_string(
        self,
        string: str,
        variables: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> str:
        """Render a template string.

        Args:
            string: String to render
            variables: Extra variables for the rendering
            kwargs: Further extra variables for rendering

        Raises:
            TemplateSyntaxError: The string (or a template it includes) is no valid template
            TemplateNotFoundError: The string includes / extends / imports an unknown template
            TemplateRenderError: Rendering failed (the original error is the `__cause__`)
        """
        variables = (variables or {}) | kwargs
        context = self._sync() | variables
        try:
            return self._native.render_str(string, **context)
        except minijinja.TemplateError as e:
            if e.kind == "TemplateNotFound":
                raise _not_found_error(e, _STRING_NAME) from e
            if e.kind == "SyntaxError":
                msg = f"Error when evaluating \n{string}\n (extra globals: {variables})"
                raise engine.TemplateSyntaxError(msg) from e
            msg = f"Error when rendering \n{string}\n (extra globals: {variables})"
            raise engine.TemplateRenderError(msg) from e
        except Exception as e:
            msg = f"Error when rendering \n{string}\n (extra globals: {variables})"
            raise engine.TemplateRenderError(msg) from e

    def render_template(
        self,
        template_name: str,
        variables: dict[str, Any] | None = None,
        block_name: str | None = None,
        parent_template: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Render a template of the loader (or a block of it).

        Args:
            template_name: Template name
            variables: Extra variables for rendering
            block_name: Render only this block of the template (its own source: blocks
                inherited from a parent template can't be rendered alone)
            parent_template: Ignored (names are not relative to the including template)
            kwargs: Further extra variables for rendering

        Raises:
            TemplateNotFoundError: The loader doesn't know the template (or one it includes)
            BlockNotFoundError: The template has no block with given name
            TemplateSyntaxError: The template is not valid
            TemplateRenderError: Rendering failed. Exceptions raised by Python functions and
                filters are not converted.
        """
        variables = (variables or {}) | kwargs
        context = self._sync() | variables
        try:
            if not block_name:
                return self._native.render_template(template_name, **context)
            source = self.get_source(template_name)
            native = self._native
            block = extract_block(
                source,
                block_name,
                native.block_start_string,
                native.block_end_string,
                native.comment_start_string,
                native.comment_end_string,
                trim_blocks=native.trim_blocks,
                lstrip_blocks=native.lstrip_blocks,
            )
            if block is None:
                raise BlockNotFoundError(block_name, template_name)
            if block.endswith("\n") and not native.keep_trailing_newline:
                block += "\n"  # the last line break of a source gets dropped
            return native.render_str(block, template_name, **context)
        except minijinja.TemplateError as e:
            if e.kind == "TemplateNotFound":
                raise _not_found_error(e, template_name) from e
            msg = f"Error in template {template_name!r}: {e}"
            if e.kind == "SyntaxError":
                raise engine.TemplateSyntaxError(msg) from e
            raise engine.TemplateRenderError(msg) from e

    def get_source(self, template_name: str) -> str:
        """Return the source of a template of the loader.

        Raises:
            TemplateNotFoundError: The loader doesn't know the template
        """
        if (source := self._load_source(template_name)) is None:
            raise engine.TemplateNotFoundError(template_name)
        return source

    def get_config(self) -> envconfig.EnvConfig:
        """All environment settings."""
        return envconfig.EnvConfig(
            **{attr: getattr(self._native, attr) for attr in _SYNTAX_ATTRS},
            newline_sequence=self.newline_sequence,
            loader=self.loader,
            undefined=self._undefined,
            engine="minijinja",
        )


MiniJinjaEnvironment = Environment


def _not_found_error(e: minijinja.TemplateError, name: str) -> engine.TemplateNotFoundError:
    # the template itself or one it includes / extends / imports
    names = re.findall(r"""template ['"](.+?)['"]""", e.message)
    return engine.TemplateNotFoundError(names[0] if names else name, str(e))


def extract_block(
    source: str,
    block_name: str,
    block_start: str = "{%",
    block_end: str = "%}",
    comment_start: str = "{#",
    comment_end: str = "#}",
    *,
    trim_blocks: bool = False,
    lstrip_blocks: bool = False,
) -> str | None:
    """Return the source inside `{% block <block_name> %}` ... `{% endblock %}`.

    Nested blocks count (the matching `endblock` is found), tags inside comments and
    `raw` blocks don't. Whitespace control of the block's own tags (`-%}` / `{%-`)
    gets applied to the returned source, like the `trim_blocks` / `lstrip_blocks`
    settings. `None` if there is no such block.

    minijinja's Python API can't render a single block, so `render_template` renders
    this source instead: definitions outside the block (`set`, `import`, macros)
    are not part of it.
    """
    bs, be = re.escape(block_start), re.escape(block_end)
    cs, ce = re.escape(comment_start), re.escape(comment_end)
    # Blank out comments and raw blocks (same length, so positions stay valid).
    hidden = re.compile(
        rf"{cs}.*?{ce}|{bs}[-+]?\s*raw\s*[-+]?{be}.*?{bs}[-+]?\s*endraw\s*[-+]?{be}", re.S
    )
    scan = hidden.sub(lambda m: " " * len(m.group()), source)
    tag = re.compile(
        rf"{bs}(?P<lws>[-+]?)\s*(?:block\s+(?P<name>\w+)|endblock)\b.*?(?P<rws>[-+]?){be}", re.S
    )
    depth = 0
    begin: int | None = None
    start_control = ""
    for match in tag.finditer(scan):
        if match.group("name") is not None:
            if begin is None and match.group("name") == block_name:
                begin, depth = match.end(), 0
                start_control = match.group("rws")
            elif begin is not None:
                depth += 1
        elif begin is not None:
            if depth == 0:
                content = source[begin : match.start()]
                if match.group("lws") == "-":
                    content = content.rstrip()
                elif lstrip_blocks and not match.group("lws"):
                    content = re.sub(r"(?<=\n)[ \t]+\Z", "", content)
                if start_control == "-":
                    content = content.lstrip()
                elif trim_blocks and not start_control:
                    content = re.sub(r"\A\r?\n", "", content)
                return content
            depth -= 1
    return None
