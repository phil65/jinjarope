import re
import types
from typing import TYPE_CHECKING, Any, Literal


if TYPE_CHECKING:
    from collections.abc import Callable


HEADER_REGEX = re.compile(r"^(#{1,6}) (.*)", flags=re.MULTILINE)
# A code block opens with at least three ` or ~ (no ` may follow ```: that's inline code)
# and closes with at least as many of them.
FENCE_REGEX = re.compile(r" {0,3}(?P<fence>`{3,}(?!.*`)|~{3,})")
LIST_ITEM_REGEX = re.compile(r" {0,3}(?:[-*+]|\d{1,9}[.)])(?: {1,4}(?=[^ ])| |$)")


def _hide_code_blocks(markdown: str) -> str:
    """Blank out fenced code blocks (same length, so positions stay valid).

    Not those in list items: an unindented line, such as a header, ends the item and with
    it the block. A block outside a list ends at its closing fence or the end of the text.
    """
    lines = markdown.split("\n")
    fence = ""  # of the block the line is in
    item = 0  # where the text of the list item starts that the line is in
    for i, original in enumerate(lines):
        line = original.rstrip().expandtabs(4)
        text = line.lstrip(" ")
        indent = len(line) - len(text)
        if fence:
            lines[i] = " " * len(original)
            if indent <= 3 and text.startswith(fence) and not text.strip(fence[0]):  # noqa: PLR2004
                fence = ""
        elif not text or (item and indent >= item):
            continue
        elif match := LIST_ITEM_REGEX.match(line):
            item = match.end()
        else:
            item = 0
            if match := FENCE_REGEX.match(line):
                fence = match["fence"]
                lines[i] = " " * len(original)
    return "\n".join(lines)


def md_link(
    text: str | None = None,
    link: str | None = None,
    tooltip: str | None = None,
) -> str:
    """Create a markdown link.

    If link is empty string or None, just the text will get returned.

    Args:
        text: Text to show for the link
        link: Target url
        tooltip: Optional tooltip
    """
    if not link:
        return text or ""
    tt = f" '{tooltip}'" if tooltip else ""
    if tooltip and "'" in tooltip:
        tt = f' "{tooltip.replace('"', "&quot;")}"'
    return f"[{text or link}]({link}{tt})"


def extract_header_section(markdown: str, section_name: str) -> str | None:
    """Extract block with given header from markdown.

    Lines in fenced code blocks don't count as headers.

    Args:
        markdown: The markdown to extract a section from
        section_name: The header of the section to extract
    """
    # After the name: closing #, spaces and the carriage return of a Windows line break
    name = re.escape(section_name)
    header_pattern = re.compile(rf"^(#+)[ \t]+{name}(?:[ \t]+#+)?[ \t]*\r?$", re.MULTILINE)
    md = str(markdown or "")
    scan = _hide_code_blocks(md)
    header_match = header_pattern.search(scan)
    if header_match is None:
        return None
    section_level = len(header_match[1])
    start_index = header_match.span()[1] + 1
    end_pattern = re.compile(f"^#{{1,{section_level}}} ", re.MULTILINE)
    end_match = end_pattern.search(scan[start_index:])
    if end_match is None:
        return md[start_index:]
    end_index = end_match.span()[0]
    return md[start_index : end_index + start_index]


def md_escape(text: str, entity_type: str | None = None) -> str:
    """Helper function to escape markup.

    Args:
        text: The text.
        entity_type: For the entity types ``PRE``, ``CODE`` and the link
                     part of ``TEXT_LINKS``, only certain characters need to be escaped.
    """
    if entity_type in ["pre", "code"]:
        escape_chars = r"\`"
    elif entity_type == "text_link":
        escape_chars = r"\)"
    else:
        escape_chars = r"_*[]()~`>#+-=|{}.!"

    return re.sub(f"([{re.escape(escape_chars)}])", r"\\\1", text)


def md_style(
    text: str,
    *,
    size: int | None = None,
    bold: bool = False,
    italic: bool = False,
    code: bool = False,
    align: Literal["left", "right", "center"] | None = None,
) -> str:
    """Apply styling to given markdown.

    Args:
        text: Text to style
        size: Optional text size
        bold: Whether styled text should be bold
        italic: Whether styled text should be italic
        code: Whether styled text should styled as (inline) code
        align: Optional text alignment
    """
    from jinjarope import htmlfilters

    if not text:
        return text or ""
    if code:  # first: markup inside of code is shown as text
        text = f"`{text}`"
    if size:
        text = f"<font size='{htmlfilters._escape_attr(size)}'>{text}</font>"
    if bold:
        text = f"**{text}**"
    if italic:
        text = f"*{text}*"
    if align:
        text = f"<p style='text-align: {htmlfilters._escape_attr(align)};'>{text}</p>"
    return text


def shift_header_levels(text: str, level_shift: int) -> str:
    """Shift the level of all headers of given text.

    The resulting levels stay between 1 and 6. Fenced code blocks are left alone.

    Args:
        text: The Text to shift the header levels from
        level_shift: Level delta. (1 means "increase level by 1")
    """
    if not level_shift:
        return text

    text = str(text or "")
    parts: list[str] = []
    position = 0
    for match in HEADER_REGEX.finditer(_hide_code_blocks(text)):
        level = min(max(len(match[1]) + level_shift, 1), 6)
        parts += [text[position : match.start(1)], "#" * level]
        position = match.end(1)
    return "".join([*parts, text[position:]])


def autoref_link(
    text: str | None = None,
    link: str | types.ModuleType | Callable[..., Any] | None = None,
) -> str:
    """Create a markdown autorefs-style link (used by MkDocs / MkDocStrings).

    If link is empty string or None, just the text will get returned.

    Args:
        text: Text to show for the link
        link: Target url
    """
    if not link:
        return text or ""
    from jinjarope import inspectfilters

    link = inspectfilters._unwrap_lazy(link)
    match link:
        case types.ModuleType():
            link = link.__name__
        case _ if callable(link):
            if (mod := link.__module__) != "builtins":
                link = f"{mod}.{link.__qualname__}"
            else:
                link = link.__qualname__

    return f"[{text or link}][{link}]"


if __name__ == "__main__":
    print(autoref_link("a", type))
