from typing import TYPE_CHECKING, Any, Literal, overload

from jinjarope import deepmerge


if TYPE_CHECKING:
    from collections.abc import Callable


SerializeFormatStr = Literal["yaml", "json", "ini", "toml"]
YamlModeStr = Literal["safe", "full", "unsafe"]


def serialize(data: Any, fmt: SerializeFormatStr, **kwargs: Any) -> str:
    """Serialize given json-like object to given format.

    Args:
        data: The data to serialize
        fmt: The serialization format
        kwargs: Keyword arguments passed to the dumper function
    """
    from yamling import dump_universal

    return dump_universal.dump(data, mode=fmt, **kwargs)


def deserialize(
    data: str,
    fmt: SerializeFormatStr,
    *,
    mode: YamlModeStr = "safe",
    **kwargs: Any,
) -> Any:
    """Deserialize text of the given format.

    Args:
        data: The data to deserialize
        fmt: The serialization format
        mode: How YAML gets loaded. "safe" only creates plain data: tags for Python objects,
              files (`!include`) and environment variables (`!ENV`) are errors. "full" allows
              files and environment variables, "unsafe" also calls of any Python function. Only
              use these two for text of your own. Other formats ignore the option.
        kwargs: Keyword arguments passed to the loader function
    """
    from yamling import load_universal

    if fmt == "yaml":
        return _load_yaml(data, mode, **kwargs)
    return load_universal.load(data, mode=fmt, **kwargs)


def _load_yaml(data: str, mode: YamlModeStr, resolve_env_vars: bool = False, **kwargs: Any) -> Any:
    """Load YAML text, also files it inherits from, with the given mode."""
    from yaml import YAMLError
    from yamling import exceptions, load_universal, yaml_loaders

    # `load_universal.load` always uses the unsafe loader and can't be told otherwise
    loader: Any = mode
    if mode == "safe":
        # `load_yaml` has no option for `!include`
        refused = {"!include"} if kwargs.get("enable_env") else {"!include", "!ENV"}
        base: Any = yaml_loaders.LOADERS["safe"]

        class SafeLoader(base):
            @classmethod
            def add_constructor(cls, tag: str, constructor: Any) -> None:
                if tag not in refused:
                    super().add_constructor(tag, constructor)

        # `serialize` writes this tag
        SafeLoader.add_constructor(
            "tag:yaml.org,2002:python/tuple", lambda ld, node: tuple(ld.construct_sequence(node))
        )
        loader = SafeLoader
    try:
        result = yaml_loaders.load_yaml(data, mode=loader, **kwargs)
    except YAMLError as e:
        msg = f"Failed to parse YAML data: {e}"
        raise exceptions.ParsingError(msg, e) from e
    return load_universal._resolve_env_vars(result) if resolve_env_vars else result


def dig(
    data: dict[str, Any] | list[Any] | str,
    *sections: str,
    keep_path: bool = False,
    dig_yaml_lists: bool = True,
) -> Any:
    """Try to get data with given section path from a dict-list structure.

    If a list is encountered and dig_yaml_lists is true, treat it like a list of
    {"identifier", {subdict}} items, as used in MkDocs config for
    plugins & extensions.
    If Key path does not exist, return None.

    Args:
        data: The data to dig into
        sections: Sections to dig into
        keep_path: Return result with original nesting
        dig_yaml_lists: Also dig into single-key->value pairs, as often found in yaml.
    """
    for i in sections:
        if isinstance(data, dict):
            if i not in data:
                return None
            data = data[i]
        elif dig_yaml_lists and isinstance(data, list):
            # this part is for yaml-style listitems
            for idx in data:
                if isinstance(idx, dict) and i in idx:
                    data = idx[i]
                    break
                if isinstance(idx, str) and idx == i:
                    data = idx
                    break
            else:
                return None
        else:
            return None
    if not keep_path:
        return data
    for section in reversed(sections):
        data = {section: data}
    return data


@overload
def merge(
    target: dict[str, Any],
    *source: dict[str, Any],
    deepcopy: bool = False,
    mergers: dict[type, Callable[[Any, Any, Any], Any]] | None = None,
) -> dict[str, Any]: ...


@overload
def merge(
    target: list[Any],
    *source: list[Any],
    deepcopy: bool = False,
    mergers: dict[type, Callable[[Any, Any, Any], Any]] | None = None,
) -> list[Any]: ...


def merge(
    target: list[Any] | dict[str, Any],
    *source: list[Any] | dict[str, Any],
    deepcopy: bool = False,
    mergers: dict[type, Callable[[Any, Any, Any], Any]] | None = None,
) -> list[Any] | dict[str, Any]:
    """Merge given data structures using mergers provided.

    Args:
        target: Data structure to merge into
        source:  Data structures to merge into target
        deepcopy: Whether to deepcopy the target
        mergers: Mergers with strategies for each type (default: additive)
    """
    import copy

    if deepcopy:
        target = copy.deepcopy(target)
    context = deepmerge.DeepMerger(mergers)
    for s in source:
        target = context.merge(s, target)
    return target
