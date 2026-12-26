"""Pure-Python Jinja2-compatible filters, tests, globals and pass-arg decorators.

Provides the small set of Jinja2 built-ins that minijinja lacks or exposes with
different arguments, plus `pass_context` / `pass_environment` / `pass_eval_context`
decorators compatible with Jinja2's `jinja_pass_arg` convention.
"""

from collections.abc import Callable, Iterable, Mapping
import enum
import html
import itertools
import random
import re
import textwrap
from typing import Any

import minijinja


class _PassArg(enum.Enum):
    CONTEXT = enum.auto()
    EVAL_CONTEXT = enum.auto()
    ENVIRONMENT = enum.auto()


def pass_context[F: Callable[..., Any]](fn: F) -> F:
    """Mark a filter/test/global callable to receive the render context as first argument."""
    fn.jinja_pass_arg = _PassArg.CONTEXT  # ty: ignore[missing-attribute]
    return fn


def pass_eval_context[F: Callable[..., Any]](fn: F) -> F:
    """Mark a filter/test/global callable to receive the eval context as first argument."""
    fn.jinja_pass_arg = _PassArg.EVAL_CONTEXT  # ty: ignore[missing-attribute]
    return fn


def pass_environment[F: Callable[..., Any]](fn: F) -> F:
    """Mark a filter/test/global callable to receive the Environment as first argument."""
    fn.jinja_pass_arg = _PassArg.ENVIRONMENT  # ty: ignore[missing-attribute]
    return fn


def do_batch(value: Iterable[Any], linecount: int, fill_with: Any = None) -> list[list[Any]]:
    """Batch items into lists of `linecount` items, padding the last batch if `fill_with` is set."""
    batches = [list(chunk) for chunk in itertools.batched(value, linecount, strict=False)]
    if fill_with is not None and batches and len(batches[-1]) < linecount:
        batches[-1].extend([fill_with] * (linecount - len(batches[-1])))
    return batches


def _keep_safe(value: Any, result: str) -> str:
    """Mark `result` as safe HTML if the `value` it was made of is."""
    return minijinja.safe(result) if hasattr(value, "__html__") else result


def do_center(value: Any, width: int = 80) -> str:
    """Center the value in a field of a given width."""
    return _keep_safe(value, str(value).center(width))


def do_filesizeformat(value: str | float, binary: bool = False) -> str:
    """Format the value like a human-readable file size (e.g. `13 kB`, `4.1 MB`)."""
    num_bytes = float(value)
    base = 1024 if binary else 1000
    prefixes = (
        ("KiB", "MiB", "GiB", "TiB", "PiB", "EiB", "ZiB", "YiB")
        if binary
        else ("kB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB")
    )
    if num_bytes == 1:
        return "1 Byte"
    if num_bytes < base:
        return f"{int(num_bytes)} Bytes"
    unit = float(base)
    prefix = prefixes[0]
    for i, prefix in enumerate(prefixes):
        unit = base ** (i + 2)
        if num_bytes < unit:
            return f"{base * num_bytes / unit:.1f} {prefix}"
    return f"{base * num_bytes / unit:.1f} {prefix}"


def do_forceescape(value: Any) -> Any:
    """Enforce HTML escaping even on already-safe strings."""
    return minijinja.escape(str(value))


def do_indent(
    s: str,
    width: int | str = 4,
    first: bool = False,
    blank: bool = False,
) -> str:
    """Indent lines of a string by `width` spaces or a prefix string (like Jinja2).

    Empty lines are left alone unless `blank` is set; lines holding only whitespace
    count as content. The first line is indented only if `first` is set.
    """
    indention = width if isinstance(width, str) else " " * width
    lines = f"{s}\n".splitlines()
    if blank:
        rv = f"\n{indention}".join(lines)
    else:
        rv = lines.pop(0)
        if lines:
            rv += "\n" + "\n".join(f"{indention}{line}" if line else line for line in lines)
    return _keep_safe(s, f"{indention}{rv}" if first else rv)


def do_random(seq: Iterable[Any]) -> Any:
    """Return a random item from a non-empty sequence."""
    items = list(seq)
    if not items:
        return None
    return random.choice(items)


def do_truncate(
    s: str,
    length: int = 255,
    killwords: bool = False,
    end: str = "...",
    leeway: int | None = None,
) -> str:
    """Truncate a string to `length` characters (matching Jinja2 semantics)."""
    text = str(s)
    if leeway is None:
        leeway = 5
    if len(text) <= length + leeway:
        return _keep_safe(s, text)
    text = text[: length - len(end)]
    if not killwords:
        text = text.rsplit(" ", 1)[0]
    if hasattr(s, "__html__"):
        end = str(minijinja.escape(end))
    return _keep_safe(s, text + end)


_URL_RE = re.compile(r"https?://[^\s<>\"']+")
# Characters ending a sentence rather than a URL ("see http://a.com.").
_URL_TRAILING_PUNCTUATION = ".,:;!?"


def _split_url_tail(url: str) -> tuple[str, str]:
    """Split trailing punctuation (and unbalanced closing parentheses) off a URL."""
    end = len(url)
    while end:
        char = url[end - 1]
        if char in _URL_TRAILING_PUNCTUATION or (
            char == ")" and url.count("(", 0, end) < url.count(")", 0, end)
        ):
            end -= 1
        else:
            break
    return url[:end], url[end:]


def do_urlize(
    value: str,
    trim_url_limit: int | None = None,
    nofollow: bool = False,
    target: str | None = None,
    rel: str | None = None,
) -> Any:
    """Convert URLs in text into clickable HTML links (the rest of the text gets escaped)."""
    rels = [r for r in (rel, "nofollow" if nofollow else None) if r]
    attrs = ""
    if rels:
        attrs += f' rel="{html.escape(" ".join(rels), quote=True)}"'
    if target:
        attrs += f' target="{html.escape(target, quote=True)}"'

    text = str(value)
    parts: list[str] = []
    pos = 0
    for match in _URL_RE.finditer(text):
        url, tail = _split_url_tail(match.group())
        if not url.partition("://")[2]:
            continue
        shown = (
            f"{url[:trim_url_limit]}..." if trim_url_limit and len(url) > trim_url_limit else url
        )
        parts.append(html.escape(text[pos : match.start()], quote=False))
        parts.append(f'<a href="{html.escape(url, quote=True)}"{attrs}>{html.escape(shown)}</a>')
        parts.append(html.escape(tail, quote=False))
        pos = match.end()
    parts.append(html.escape(text[pos:], quote=False))
    return minijinja.safe("".join(parts))


def do_wordcount(s: str) -> int:
    """Count the words in a string."""
    return len(re.findall(r"\w+", str(s)))


def do_wordwrap(
    s: str,
    width: int = 79,
    break_long_words: bool = True,
    wrapstring: str | None = None,
    break_on_hyphens: bool = True,
) -> str:
    """Wrap a string to the given width."""
    wrapper = textwrap.TextWrapper(
        width=width,
        expand_tabs=False,
        replace_whitespace=False,
        drop_whitespace=True,
        break_long_words=break_long_words,
        break_on_hyphens=break_on_hyphens,
    )
    sep = "\n" if wrapstring is None else wrapstring
    return sep.join(sep.join(wrapper.wrap(line)) if line else "" for line in str(s).splitlines())


_ATTR_KEY_RE = re.compile(r"[\s/>=]", flags=re.ASCII)


def do_xmlattr(d: Mapping[str, Any], autospace: bool = True) -> Any:
    """Format a mapping as HTML/XML attributes (`key="value"`).

    Raises:
        ValueError: A key contains a space, `/`, `>` or `=` (it would inject attributes)
    """
    for key in d:
        if _ATTR_KEY_RE.search(str(key)) is not None:
            msg = f"Invalid character in attribute name: {key!r}"
            raise ValueError(msg)
    items = [
        f'{html.escape(str(k), quote=True)}="{html.escape(str(v), quote=True)}"'
        for k, v in d.items()
        if v is not None
    ]
    result = " ".join(items)
    if autospace and result:
        result = f" {result}"
    return minijinja.safe(result)


class Cycler:
    """Cycle through values by yielding them one at a time, then restarting."""

    def __init__(self, *items: Any) -> None:
        if not items:
            msg = "at least one item has to be provided"
            raise RuntimeError(msg)
        self.items = items
        self.pos = 0

    def reset(self) -> None:
        self.pos = 0

    @property
    def current(self) -> Any:
        return self.items[self.pos]

    def next(self) -> Any:
        rv = self.current
        self.pos = (self.pos + 1) % len(self.items)
        return rv

    __next__ = next  # noqa: A003


class Joiner:
    """Tiny helper to join sections in a loop (`{{ joiner() }}`)."""

    def __init__(self, sep: str = ", ") -> None:
        self.sep = sep
        self.used = False

    def __call__(self) -> str:
        if not self.used:
            self.used = True
            return ""
        return self.sep


_LOREM_WORDS = (
    "lorem",
    "ipsum",
    "dolor",
    "sit",
    "amet",
    "consectetur",
    "adipiscing",
    "elit",
    "sed",
    "do",
    "eiusmod",
    "tempor",
    "incididunt",
    "ut",
    "labore",
    "et",
    "dolore",
    "magna",
    "aliqua",
    "ut",
    "enim",
    "ad",
    "minim",
    "veniam",
    "quis",
    "nostrud",
    "exercitation",
    "ullamco",
    "laboris",
    "nisi",
    "ut",
    "aliquip",
    "ex",
    "ea",
    "commodo",
    "consequat",
    "duis",
    "aute",
    "irure",
    "dolor",
    "in",
    "reprehenderit",
    "in",
    "voluptate",
    "velit",
    "esse",
    "cillum",
    "dolore",
    "eu",
    "fugiat",
    "nulla",
    "pariatur",
    "excepteur",
    "sint",
    "occaecat",
    "cupidatat",
    "non",
    "proident",
    "sunt",
    "in",
    "culpa",
    "qui",
    "officia",
    "deserunt",
    "mollit",
    "anim",
    "id",
    "est",
    "laborum",
)


def generate_lorem_ipsum(
    n: int = 5,
    html: bool = True,
    min: int = 20,  # noqa: A002
    max: int = 100,  # noqa: A002
) -> Any:
    """Generate lorem ipsum text for templates."""
    paragraphs: list[str] = []
    for _ in range(n):
        count = random.randint(min, max)
        words = [random.choice(_LOREM_WORDS) for _ in range(count)]
        words[0] = words[0].capitalize()
        para = f"{' '.join(words)}."
        paragraphs.append(f"<p>{para}</p>" if html else para)
    result = "\n".join(paragraphs)
    return minijinja.safe(result) if html else result


COMPAT_FILTERS: dict[str, Callable[..., Any]] = {
    "batch": do_batch,
    "center": do_center,
    "filesizeformat": do_filesizeformat,
    "forceescape": do_forceescape,
    "indent": do_indent,
    "random": do_random,
    "truncate": do_truncate,
    "urlize": do_urlize,
    "wordcount": do_wordcount,
    "wordwrap": do_wordwrap,
    "xmlattr": do_xmlattr,
}

COMPAT_TESTS: dict[str, Callable[..., bool]] = {
    "callable": callable,
}

COMPAT_GLOBALS: dict[str, Any] = {
    "dict": dict,
    "cycler": Cycler,
    "joiner": Joiner,
    "lipsum": generate_lorem_ipsum,
}
