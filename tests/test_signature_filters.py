"""Signature filters with annotations naming TYPE_CHECKING-only imports (PEP 649)."""

from annotationlib import Format
import inspect
from typing import TYPE_CHECKING

import pytest

import jinjarope
from jinjarope import inspectfilters, iterfilters, textfilters


if TYPE_CHECKING:
    from fractions import Fraction


def uses_missing_name(value: Fraction, n: int = 1) -> str:
    return str(n)


def test_format_signature_falls_back_to_source_strings() -> None:
    result = textfilters.format_signature(uses_missing_name)
    assert result == "(value: 'Fraction', n: 'int' = 1) -> 'str'"


def test_format_signature_evaluates_when_possible() -> None:
    assert textfilters.format_signature(iterfilters.do_zip) == (
        "(*items: collections.abc.Iterable[T]) -> collections.abc.Iterator[tuple[T, ...]]"
    )


def test_format_filter_signature() -> None:
    result = textfilters.format_filter_signature(uses_missing_name, "ffs")
    assert result == "value: 'Fraction' | ffs(n: 'int' = 1) -> 'str'"


def test_get_signature() -> None:
    sig = inspectfilters.get_signature(uses_missing_name)
    assert list(sig.parameters) == ["value", "n"]
    assert sig.parameters["value"].annotation == "Fraction"


class WithSignature:
    """Like pydantic models: `inspect.signature` returns this very object."""

    __signature__ = inspect.signature(uses_missing_name, annotation_format=Format.STRING)


def test_signature_filters_do_not_change_the_signature() -> None:
    @jinjarope.pass_context
    def fn() -> None: ...

    fn.__signature__ = inspect.signature(lambda ctx, a, b=1: None)  # ty: ignore[unresolved-attribute]
    for _ in range(3):
        result = textfilters.format_filter_signature(WithSignature, "ffs")
        assert result.startswith("value: 'Fraction' | ffs(n: 'int' = 1)")
        assert textfilters.format_filter_signature(fn, "ffs") == "a | ffs(b=1)"
        assert textfilters.format_signature(fn, remove_jinja_arg=True) == "(a, b=1)"
        textfilters.format_signature.cache_clear()
    assert list(inspect.signature(WithSignature).parameters) == ["value", "n"]
    assert list(inspect.signature(fn).parameters) == ["ctx", "a", "b"]


def test_format_filter_signature_without_parameters() -> None:
    with pytest.raises(ValueError, match="takes no argument"):
        textfilters.format_filter_signature(lambda: None, "ffs")
