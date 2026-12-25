import annotationlib
from collections.abc import Callable, Iterator
import contextlib
import functools
import importlib
import inspect
import logging
import pathlib
import types
from typing import Annotated, Any, Union, cast, get_args, get_origin


logger = logging.getLogger(__name__)


HasCodeType = (
    types.ModuleType
    | type
    | types.MethodType
    | types.FunctionType
    | types.TracebackType
    | types.FrameType
    | types.CodeType
    | Callable[..., Any]
)


def _cached_list[F: Callable[..., list[Any]]](fn: F) -> F:
    """Like `functools.cache`, but each caller gets an own list (without duplicates)."""
    cached = functools.cache(fn)

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> list[Any]:
        return list(dict.fromkeys(cached(*args, **kwargs)))

    wrapper.cache_clear = cached.cache_clear  # ty: ignore[missing-attribute]
    return cast(F, wrapper)


@_cached_list
def list_subclasses[ClassType: type](
    klass: ClassType,
    *,
    recursive: bool = True,
    filter_abstract: bool = False,
    filter_generic: bool = True,
    filter_locals: bool = True,
) -> list[ClassType]:
    """Return list of all subclasses of given klass.

    Note: This call is cached. Consider iter_subclasses for uncached iterating.

    Args:
        klass: class to get subclasses from
        filter_abstract: whether abstract base classes should be included.
        filter_generic: whether generic base classes should be included.
        filter_locals: whether local base classes should be included.
        recursive: whether to also get subclasses of subclasses.
    """
    return list(
        iter_subclasses(
            klass,
            recursive=recursive,
            filter_abstract=filter_abstract,
            filter_generic=filter_generic,
            filter_locals=filter_locals,
        ),
    )


def iter_subclasses[ClassType: type](
    klass: ClassType,
    *,
    recursive: bool = True,
    filter_abstract: bool = False,
    filter_generic: bool = True,
    filter_locals: bool = True,
) -> Iterator[ClassType]:
    """(Recursively) iterate all subclasses of given klass.

    Args:
        klass: class to get subclasses from
        filter_abstract: whether abstract base classes should be included.
        filter_generic: whether generic base classes should be included.
        filter_locals: whether local base classes should be included.
        recursive: whether to also get subclasses of subclasses.
    """
    if getattr(klass.__subclasses__, "__self__", None) is None:
        return
    for kls in cast(list[ClassType], klass.__subclasses__()):
        if recursive:
            yield from iter_subclasses(
                kls,
                filter_abstract=filter_abstract,
                filter_generic=filter_generic,
                filter_locals=filter_locals,
            )
        if filter_abstract and inspect.isabstract(kls):
            continue
        if filter_generic and kls.__qualname__.endswith("]"):
            continue
        if filter_locals and "<locals>" in kls.__qualname__:
            continue
        yield kls


@_cached_list
def list_baseclasses(
    klass: type,
    *,
    recursive: bool = True,
    filter_abstract: bool = False,
    filter_generic: bool = True,
    filter_locals: bool = True,
) -> list[type]:
    """Return list of all baseclasses of given klass.

    Args:
        klass: class to get subclasses from
        filter_abstract: whether abstract base classes should be included.
        filter_generic: whether generic base classes should be included.
        filter_locals: whether local base classes should be included.
        recursive: whether to also get baseclasses of baseclasses.
    """
    return list(
        iter_baseclasses(
            klass,
            recursive=recursive,
            filter_abstract=filter_abstract,
            filter_generic=filter_generic,
            filter_locals=filter_locals,
        ),
    )


def iter_baseclasses(
    klass: type,
    *,
    recursive: bool = True,
    filter_abstract: bool = False,
    filter_generic: bool = True,
    filter_locals: bool = True,
) -> Iterator[type]:
    """(Recursively) iterate all baseclasses of given klass.

    Args:
        klass: class to get subclasses from
        filter_abstract: whether abstract base classes should be included.
        filter_generic: whether generic base classes should be included.
        filter_locals: whether local base classes should be included.
        recursive: whether to also get baseclasses of baseclasses.
    """
    for kls in klass.__bases__:
        if recursive:
            yield from iter_baseclasses(
                kls,
                recursive=recursive,
                filter_abstract=filter_abstract,
                filter_generic=filter_generic,
                filter_locals=filter_locals,
            )
        if filter_abstract and inspect.isabstract(kls):
            continue
        if filter_generic and kls.__qualname__.endswith("]"):
            continue
        if filter_locals and "<locals>" in kls.__qualname__:
            continue
        yield kls


def _unwrap_lazy(obj: Any) -> Any:
    """Return the function behind a filter / test which gets imported on first use."""
    from jinjarope import jinjafile

    return obj.__wrapped__ if isinstance(obj, jinjafile.LazyCallable) else obj


@functools.cache
def get_doc(
    obj: Any,
    *,
    escape: bool = False,
    fallback: str = "",
    from_base_classes: bool = False,
    only_summary: bool = False,
    only_description: bool = False,
) -> str:
    """Get __doc__ for given object.

    Args:
        obj: Object to get docstrings from, or import path string
            (supports both "module.path:object" and "module.path.object")
        escape: Whether docstrings should get escaped
        fallback: Fallback in case docstrings dont exist
        from_base_classes: Use base class docstrings if docstrings dont exist
        only_summary: Only return first line of docstrings
        only_description: Only return block after first line
    """
    from jinjarope import mdfilters

    # Handle string import paths
    if isinstance(obj, str):
        # Try colon notation first (module.path:object)
        if ":" in obj:
            module_path, obj_name = obj.rsplit(":", 1)
            try:
                module = importlib.import_module(module_path)
                obj = getattr(module, obj_name)
            except (ImportError, AttributeError) as e:
                logger.debug(f"Failed to import {obj}: {e}")  # noqa: G004
                return fallback
        else:
            # Try dot notation (module.path.object)
            parts = obj.rsplit(".", 1)
            if len(parts) == 2:  # noqa: PLR2004
                module_path, obj_name = parts
                try:
                    module = importlib.import_module(module_path)
                    obj = getattr(module, obj_name)
                except ImportError, AttributeError:
                    # Maybe the whole thing is a module?
                    try:
                        obj = importlib.import_module(obj)
                    except ImportError as e:
                        logger.debug(f"Failed to import {obj}: {e}")  # noqa: G004
                        return fallback
            else:
                # Just a module name
                try:
                    obj = importlib.import_module(obj)
                except ImportError as e:
                    logger.debug(f"Failed to import {obj}: {e}")  # noqa: G004
                    return fallback

    obj = _unwrap_lazy(obj)
    match obj:
        case _ if from_base_classes:
            doc = inspect.getdoc(obj)
        case _ if obj.__doc__:
            doc = inspect.cleandoc(obj.__doc__)
        case _:
            doc = None
    if not doc:
        return fallback
    if only_summary:
        doc = doc.split("\n")[0]
    if only_description:
        doc = "\n".join(doc.split("\n")[1:])
    return mdfilters.md_escape(doc) if doc and escape else doc


def get_attribute(obj: Any, name: str, *default: Any) -> Any:
    """Return an attribute of an object (Python's `getattr`, as a filter).

    Also reaches attributes starting with an underscore, which minijinja hides from
    `obj.attr` (`{{ cls | getattr("__name__") }}` works with both engines).

    Args:
        obj: The object
        name: The attribute name
        default: Value to return if the attribute doesn't exist (else AttributeError)
    """
    return getattr(obj, name, *default)


def get_annotations(obj: Any, **kwargs: Any) -> dict[str, Any]:
    """Return the annotations of a callable, class or module.

    They are returned as text if they can't be evaluated (names imported only under
    `TYPE_CHECKING`).

    Args:
        obj: Object to get annotations for
        kwargs: Keyword arguments passed to `inspect.get_annotations`
    """
    obj = _unwrap_lazy(obj)
    try:
        return inspect.get_annotations(obj, **kwargs)
    except NameError:
        return inspect.get_annotations(obj, format=annotationlib.Format.STRING)


def get_argspec(obj: Any, remove_self: bool = True) -> inspect.FullArgSpec:
    """Return a cleaned-up FullArgSpec for given callable.

    ArgSpec is cleaned up by removing `self` from method callables.

    Args:
        obj: A callable python object
        remove_self: Whether to remove "self" argument from method argspecs
    """
    obj = _unwrap_lazy(obj)
    if not callable(obj):
        msg = f"{obj} is not callable"
        raise TypeError(msg)
    try:
        sig = _get_signature(obj if remove_self else _get_function(obj))
    except ValueError:  # builtins without signature, like `dict`
        return inspect.FullArgSpec([], "args", "kwargs", None, [], None, {})
    kinds = inspect.Parameter
    params = sig.parameters.values()
    args = [p for p in params if p.kind in {kinds.POSITIONAL_ONLY, kinds.POSITIONAL_OR_KEYWORD}]
    kwonly = [p for p in params if p.kind is kinds.KEYWORD_ONLY]
    annotations = {p.name: p.annotation for p in params} | {"return": sig.return_annotation}
    return inspect.FullArgSpec(
        args=[p.name for p in args],
        varargs=next((p.name for p in params if p.kind is kinds.VAR_POSITIONAL), None),
        varkw=next((p.name for p in params if p.kind is kinds.VAR_KEYWORD), None),
        defaults=tuple(p.default for p in args if p.default is not kinds.empty) or None,
        kwonlyargs=[p.name for p in kwonly],
        kwonlydefaults={p.name: p.default for p in kwonly if p.default is not kinds.empty} or None,
        annotations={k: v for k, v in annotations.items() if v is not kinds.empty},
    )


def _get_function(obj: Any) -> Any:
    """Return the function behind a method, class or instance, whose signature has `self`."""
    if inspect.ismethod(obj):
        return obj.__func__
    if inspect.isclass(obj):
        if obj.__init__ is not object.__init__:
            return obj.__init__
        return obj.__new__ if obj.__new__ is not object.__new__ else lambda self: None
    call = type(obj).__call__
    return call if inspect.isfunction(call) else obj


def get_deprecated_message(obj: Any) -> str | None:
    """Return deprecated message (created by deprecated decorator).

    Args:
        obj: Object to check
    """
    return obj.__deprecated__ if hasattr(obj, "__deprecated__") else None


@functools.cache
def get_source(obj: HasCodeType) -> str:
    """Cached wrapper for inspect.getsource.

    Args:
        obj: Object to return source for.
    """
    return inspect.getsource(obj)


@functools.cache
def get_source_lines(obj: HasCodeType) -> tuple[list[str], int]:
    """Cached wrapper for inspect.getsourcelines.

    Args:
        obj: Object to return source lines for.
    """
    return inspect.getsourcelines(obj)


@functools.cache
def get_signature(obj: Callable[..., Any]) -> inspect.Signature:
    """Cached wrapper for inspect.signature.

    Args:
        obj: Callable to get a signature for.
    """
    return _get_signature(obj)


def _get_signature(obj: Callable[..., Any]) -> inspect.Signature:
    try:
        return inspect.signature(obj)
    except NameError:  # annotation names imported only under TYPE_CHECKING (PEP 649)
        return inspect.signature(obj, annotation_format=annotationlib.Format.STRING)


@functools.cache
def get_members(
    obj: object, predicate: Callable[[Any], bool] | None = None
) -> list[tuple[str, Any]]:
    """Cached version of inspect.getmembers.

    Args:
        obj: Object to get members for
        predicate: Optional predicate for the members
    """
    return inspect.getmembers(obj, predicate)


@functools.cache
def get_file(obj: HasCodeType) -> pathlib.Path | None:
    """Cached wrapper for inspect.getfile.

    Args:
        obj: Object to get file for
    """
    with contextlib.suppress(TypeError):
        return pathlib.Path(inspect.getfile(inspect.unwrap(_unwrap_lazy(obj))))
    return None


def _for_lazy(test: Callable[[Any], bool]) -> Callable[[Any], bool]:
    """Make a test look at the function behind a filter / test, not at its lazy proxy."""

    @functools.wraps(test)
    def wrapper(obj: Any) -> bool:
        return test(_unwrap_lazy(obj))

    return wrapper


is_class = _for_lazy(inspect.isclass)
is_function = _for_lazy(inspect.isfunction)
is_routine = _for_lazy(inspect.isroutine)
is_generatorfunction = _for_lazy(inspect.isgeneratorfunction)
is_coroutinefunction = _for_lazy(inspect.iscoroutinefunction)
is_asyncgenfunction = _for_lazy(inspect.isasyncgenfunction)


def iter_union_types(
    union_type: Any,
    *,
    filter_none: bool = True,
) -> Iterator[type]:
    """Iterate through all types in a Union.

    Handles unwrapping of Annotated types automatically.

    Args:
        union_type: A Union type (e.g., Union[A, B, C] or A | B | C)
        filter_none: Whether to filter out NoneType from the results

    Yields:
        Each type found in the union

    Example:
        >>> from typing import Union
        >>> for typ in iter_union_types(Union[str, int, None]):
        ...     print(typ)
        <class 'str'>
        <class 'int'>
    """
    # Unwrap Annotated if needed
    origin = get_origin(union_type)
    if origin is Annotated:
        # Get the actual type from Annotated[Union[...], ...]
        union_type = get_args(union_type)[0]
        origin = get_origin(union_type)

    # Check if it's a Union type
    if origin not in (Union, types.UnionType):
        msg = f"Expected Union type, got: {union_type}"
        raise TypeError(msg)

    # Get all types in the union
    union_args = get_args(union_type)

    for arg in union_args:
        if filter_none and arg is type(None):
            continue
        yield arg


if __name__ == "__main__":
    doc = get_doc(str)

    # Test iter_union_types
    from typing import Annotated

    print("\n--- Testing iter_union_types ---")

    # Basic union
    union_type = str | int | float
    print("\nUnion: str | int | float")
    for typ in iter_union_types(union_type):
        print(f"  - {typ}")

    # Union with None (filtered by default)
    union_with_none = str | int | None
    print("\nUnion with None (filtered): str | int | None")
    for typ in iter_union_types(union_with_none):
        print(f"  - {typ}")

    # Union with None (not filtered)
    print("\nUnion with None (not filtered): str | int | None")
    for typ in iter_union_types(union_with_none, filter_none=False):
        print(f"  - {typ}")

    # Annotated union
    annotated_union = Annotated[str | int, "some metadata"]
    print("\nAnnotated Union: Annotated[str | int, 'metadata']")
    for typ in iter_union_types(annotated_union):
        print(f"  - {typ}")
