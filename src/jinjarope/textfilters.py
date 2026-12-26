import annotationlib
import datetime as dt
import functools
import inspect
import io
import re
import tokenize
from typing import TYPE_CHECKING, Any
import unicodedata

from jinjarope import utils


# someText, HTMLParser, Some Text
CASE_PATTERN = re.compile(
    r"(?<=[^\W_A-Z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][^\W\d_A-Z])|(?<=\S)\s+(?=\S)"
)


if TYPE_CHECKING:
    from collections.abc import Callable
    import os


def removesuffix(text: str, suffix: str) -> str:
    """Return given suffix from text.

    Args:
        text: The text to strip the suffix from
        suffix: The suffix to remove
    """
    return text.removesuffix(suffix)


def removeprefix(text: str, prefix: str) -> str:
    """Return given prefix from text.

    Args:
        text: The text to strip the prefix from
        prefix: The prefix to remove
    """
    return text.removeprefix(prefix)


def lstrip(text: str, chars: str | None = None) -> str:
    """Strip given chars from beginning of string.

    Args:
        text: The text to strip the chars from
        chars: The chars to remove
    """
    return text.lstrip(chars)


def rstrip(text: str, chars: str | None = None) -> str:
    """Strip given chars from end of string.

    Args:
        text: The text to strip the chars from
        chars: The chars to remove
    """
    return text.rstrip(chars)


def lower_camel_case(text: str) -> str:
    """Convert given text to lower-camel-case.

    Args:
        text: The string to convert
    """
    # do nothing if nothing to camel
    if "_" not in text:
        return text
    first, *others = text.split("_")
    return "".join([first.lower(), *map(str.title, others)])


def snake_case(text: str) -> str:
    """Convert given text to snake-case.

    Args:
        text: The string to convert
    """
    #  don't snake-case snakes.
    if "_" in text:
        return text
    return CASE_PATTERN.sub("_", text).lower()


@functools.cache
def format_code(code: str, line_length: int = 100) -> str:
    """Format code to given line length using `black`.

    Args:
        code: The code to format
        line_length: Line length limit for formatted code
    """
    code = code.strip()
    if len(code) < line_length:
        return code
    formatter = utils._get_black_formatter()
    return formatter(code, line_length)


@functools.cache
def extract_body(src: str) -> str:
    """Get body of source code of given function / class.

    Strips off the signature / decorators.

    Args:
        src: Source code to extract the body from
    """
    lines = src.split("\n")
    if (end := _find_signature_end(src)) is None:  # e.g. the line of a lambda
        first = next((i for i in lines if not i.strip().startswith("@")), "")
        return first.strip().rsplit(":")[-1].strip()
    line_no, column = end
    body = lines[line_no:]
    rest = lines[line_no - 1][column:].strip()
    if rest and not rest.startswith("#"):  # def fn(): return 1
        body.insert(0, rest)
    return "\n".join(body).rstrip("\n")


def _find_signature_end(src: str) -> tuple[int, int] | None:
    """Return line number and column behind the colon of the first def / class statement."""
    depth = 0
    in_decorator = in_signature = False
    try:
        for token in tokenize.generate_tokens(io.StringIO(src).readline):
            if token.type == tokenize.NEWLINE:
                in_decorator = False
            if in_decorator or token.type not in {tokenize.OP, tokenize.NAME}:
                continue
            match token.string:
                case "(" | "[" | "{":
                    depth += 1
                case ")" | "]" | "}":
                    depth -= 1
                case ":" if in_signature and not depth:
                    return token.end
                case "def" | "class":
                    in_signature = True
                case "@" if not in_signature:
                    in_decorator = True
                case "async":
                    pass
                case _ if not in_signature:
                    return None
    except SyntaxError, tokenize.TokenError:
        pass
    return None


def _get_signature(
    fn: Callable[..., Any], *, follow_wrapped: bool, eval_str: bool
) -> inspect.Signature:
    """Signature with evaluated annotations, or their source strings.

    Annotations are evaluated lazily (PEP 649). Without `eval_str`, or when they can't be
    evaluated (names imported only under `TYPE_CHECKING`), use their source text.
    """
    if eval_str:
        try:
            return inspect.signature(fn, follow_wrapped=follow_wrapped, eval_str=True)
        except TypeError, NameError:
            pass
        try:  # string annotations stay strings, the rest is evaluated
            return inspect.signature(fn, follow_wrapped=follow_wrapped)
        except TypeError, NameError:
            pass
    return inspect.signature(
        fn, follow_wrapped=follow_wrapped, annotation_format=annotationlib.Format.STRING
    )


def _pop_param(sig: inspect.Signature, fn: Any) -> tuple[inspect.Parameter, inspect.Signature]:
    """Return the first parameter and the signature without it.

    Always a new signature: `inspect.signature` may return the `__signature__` of a class
    or function itself.
    """
    if not sig.parameters:
        msg = f"{fn!r} takes no argument for the filtered value"
        raise ValueError(msg)
    first, *rest = sig.parameters.values()
    return first, sig.replace(parameters=rest)


@functools.cache
def format_signature(
    fn: Callable[..., Any],
    follow_wrapped: bool = True,
    eval_str: bool = True,
    remove_jinja_arg: bool = False,
) -> str:
    """Format signature of a callable.

    Args:
        fn: The callable to format the signature from
        follow_wrapped: Whether to unwrap the callable
        eval_str: Un-stringize annotations using eval
        remove_jinja_arg: If true, remove the first argument for pass_xyz decorated fns.
    """
    sig = _get_signature(fn, follow_wrapped=follow_wrapped, eval_str=eval_str)
    if remove_jinja_arg and hasattr(fn, "jinja_pass_arg"):
        # for @pass_xyz decorated functions
        _, sig = _pop_param(sig, fn)
    return str(sig)


def format_filter_signature(
    fn: Callable[..., Any],
    filter_name: str,
    follow_wrapped: bool = True,
    eval_str: bool = False,
) -> str:
    """Create a signature for a jinja filter based on filter name and callable.

    Outputs text in shape of
    "code: 'str' | test(line_length: 'int' = 100)"

    Args:
        fn: The callable to format the signature from
        filter_name: Name of the jinja filter
        follow_wrapped: Whether to unwrap the callable
        eval_str: Un-stringize annotations using eval
    """
    sig = _get_signature(fn, follow_wrapped=follow_wrapped, eval_str=eval_str)
    if hasattr(fn, "jinja_pass_arg"):
        # for @pass_xyz decorated functions
        _, sig = _pop_param(sig, fn)
    first_val, sig = _pop_param(sig, fn)
    return f"{first_val} | {filter_name}{sig}"


def slugify(text: str | os.PathLike[str]) -> str:
    """Create a slug for given text.

    Returned text only contains letters and digits (of all scripts), underscores and,
    except at the start, dots.

    Args:
        text: text to get a slug for
    """
    slug = ""
    for char in unicodedata.normalize("NFC", str(text).lower()):
        # Marks such as vowel signs are part of the letter before. The variation selectors
        # of emojis (invisible) are marks, too.
        is_mark = unicodedata.category(char) in {"Mn", "Mc"} and char not in "\ufe0e\ufe0f"
        keep = char.isalnum() or char in "_." or (is_mark and slug[-1:] not in {"", "_", "."})
        slug += char if keep else "_"
    return slug.lstrip(".")


def dirname_to_title(dirname: str | os.PathLike[str]) -> str:
    """Return a page tile obtained from a directory name.

    Replaces dashes and underscores with spaces and capitalizes the first letter
    in case all letters are lowercase

    Args:
        dirname: directory to get a title for
    """
    title = str(dirname)
    title = title.replace("-", " ").replace("_", " ")
    if title.lower() == title:
        title = title.capitalize()

    return title


def escape(text: str) -> str:
    """Escape HTML special characters using minijinja.

    Args:
        text: text to escape
    """
    import minijinja

    return str(minijinja.escape(text))


def format_timestamp(timestamp: float, fmt: str) -> str:
    """Format Unix timestamp to date string.

    Args:
        timestamp: Unix timestamp to format
        fmt: Format string according to strftime() format codes

    Returns:
        Formatted date string
    """
    return dt.datetime.fromtimestamp(timestamp).strftime(fmt)


if __name__ == "__main__":
    code = "def test(sth, fsjkdalfjksdalfjsadk, fjskldjfkdsljf, fsdkjlafjkdsafj): pass"
    result = format_code(code, line_length=50)
