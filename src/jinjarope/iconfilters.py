from enum import StrEnum
from typing import TYPE_CHECKING, Final, Literal, TypedDict

from jinjarope import icons


if TYPE_CHECKING:
    import os

    from jinjarope.utils import AnyPath


class AsciiIcon(StrEnum):
    """ASCII icons for different file types."""

    # Default icons
    FOLDER = "📁"
    FILE = "📄"
    HIDDEN = "🔒"
    SYMLINK = "🔗"

    # Documents
    PDF = "📕"
    DOC = "📘"
    TXT = "📝"
    PRESENTATION = "📊"
    SPREADSHEET = "📈"
    EBOOK = "📚"

    # Code
    PYTHON = "🐍"
    JAVA = "☕"
    JS = "📜"
    HTML = "🌐"
    CSS = "🎨"
    CPP = "⚡"
    RUST = "🦀"
    GO = "🐹"
    RUBY = "💎"
    PHP = "🐘"
    SWIFT = "🎯"
    KOTLIN = "🎳"

    # Config & Data
    JSON = "📊"
    CSV = "📑"
    XML = "📐"
    YAML = "⚙️"
    INI = "🔧"
    ENV = "🔐"
    SQL = "🗄️"
    TOML = "⚡"

    # Media
    IMAGE = "🖼️"
    VIDEO = "🎥"
    AUDIO = "🎵"
    FONT = "🔤"
    MODEL_3D = "💠"

    # Design
    PSD = "🎨"
    AI = "🖌️"
    SKETCH = "✏️"
    FIGMA = "🎯"

    # Archives
    ARCHIVE = "📦"
    BACKUP = "💾"

    # Executables & Binaries
    EXECUTABLE = "⚙️"
    DLL = "🔌"
    BINARY = "👾"

    # Development
    GIT = "🌿"
    DOCKERFILE = "🐋"
    LOG = "📋"
    TEST = "🧪"

    # Special
    TEMP = "⌛"
    TRASH = "🗑️"
    LOCK = "🔒"


EXTENSION_MAP: Final[dict[str, AsciiIcon]] = {
    # Documents
    ".pdf": AsciiIcon.PDF,
    ".doc": AsciiIcon.DOC,
    ".docx": AsciiIcon.DOC,
    ".txt": AsciiIcon.TXT,
    ".md": AsciiIcon.TXT,
    ".rst": AsciiIcon.TXT,
    ".rtf": AsciiIcon.TXT,
    ".ppt": AsciiIcon.PRESENTATION,
    ".pptx": AsciiIcon.PRESENTATION,
    ".xls": AsciiIcon.SPREADSHEET,
    ".xlsx": AsciiIcon.SPREADSHEET,
    ".csv": AsciiIcon.CSV,
    ".epub": AsciiIcon.EBOOK,
    ".mobi": AsciiIcon.EBOOK,
    # Code
    ".py": AsciiIcon.PYTHON,
    ".pyi": AsciiIcon.PYTHON,
    ".ipynb": AsciiIcon.PYTHON,
    ".java": AsciiIcon.JAVA,
    ".class": AsciiIcon.JAVA,
    ".jar": AsciiIcon.JAVA,
    ".js": AsciiIcon.JS,
    ".jsx": AsciiIcon.JS,
    ".ts": AsciiIcon.JS,
    ".tsx": AsciiIcon.JS,
    ".html": AsciiIcon.HTML,
    ".htm": AsciiIcon.HTML,
    ".css": AsciiIcon.CSS,
    ".scss": AsciiIcon.CSS,
    ".sass": AsciiIcon.CSS,
    ".less": AsciiIcon.CSS,
    ".cpp": AsciiIcon.CPP,
    ".cc": AsciiIcon.CPP,
    ".c": AsciiIcon.CPP,
    ".hpp": AsciiIcon.CPP,
    ".h": AsciiIcon.CPP,
    ".rs": AsciiIcon.RUST,
    ".go": AsciiIcon.GO,
    ".rb": AsciiIcon.RUBY,
    ".php": AsciiIcon.PHP,
    ".swift": AsciiIcon.SWIFT,
    ".kt": AsciiIcon.KOTLIN,
    # Config & Data
    ".json": AsciiIcon.JSON,
    ".xml": AsciiIcon.XML,
    ".yaml": AsciiIcon.YAML,
    ".yml": AsciiIcon.YAML,
    ".ini": AsciiIcon.INI,
    ".env": AsciiIcon.ENV,
    ".sql": AsciiIcon.SQL,
    ".toml": AsciiIcon.TOML,
    ".db": AsciiIcon.SQL,
    ".sqlite": AsciiIcon.SQL,
    # Media
    ".jpg": AsciiIcon.IMAGE,
    ".jpeg": AsciiIcon.IMAGE,
    ".png": AsciiIcon.IMAGE,
    ".gif": AsciiIcon.IMAGE,
    ".svg": AsciiIcon.IMAGE,
    ".webp": AsciiIcon.IMAGE,
    ".ico": AsciiIcon.IMAGE,
    ".mp4": AsciiIcon.VIDEO,
    ".avi": AsciiIcon.VIDEO,
    ".mov": AsciiIcon.VIDEO,
    ".mkv": AsciiIcon.VIDEO,
    ".webm": AsciiIcon.VIDEO,
    ".mp3": AsciiIcon.AUDIO,
    ".wav": AsciiIcon.AUDIO,
    ".flac": AsciiIcon.AUDIO,
    ".m4a": AsciiIcon.AUDIO,
    ".ogg": AsciiIcon.AUDIO,
    ".ttf": AsciiIcon.FONT,
    ".otf": AsciiIcon.FONT,
    ".woff": AsciiIcon.FONT,
    ".woff2": AsciiIcon.FONT,
    ".obj": AsciiIcon.MODEL_3D,
    ".fbx": AsciiIcon.MODEL_3D,
    ".blend": AsciiIcon.MODEL_3D,
    # Design
    ".psd": AsciiIcon.PSD,
    ".ai": AsciiIcon.AI,
    ".sketch": AsciiIcon.SKETCH,
    ".fig": AsciiIcon.FIGMA,
    # Archives
    ".zip": AsciiIcon.ARCHIVE,
    ".tar": AsciiIcon.ARCHIVE,
    ".gz": AsciiIcon.ARCHIVE,
    ".7z": AsciiIcon.ARCHIVE,
    ".rar": AsciiIcon.ARCHIVE,
    ".bak": AsciiIcon.BACKUP,
    # Executables & Binaries
    ".exe": AsciiIcon.EXECUTABLE,
    ".msi": AsciiIcon.EXECUTABLE,
    ".app": AsciiIcon.EXECUTABLE,
    ".sh": AsciiIcon.EXECUTABLE,
    ".dll": AsciiIcon.DLL,
    ".so": AsciiIcon.DLL,
    ".dylib": AsciiIcon.DLL,
    ".bin": AsciiIcon.BINARY,
    # Development
    ".git": AsciiIcon.GIT,
    ".gitignore": AsciiIcon.GIT,
    ".dockerfile": AsciiIcon.DOCKERFILE,
    ".log": AsciiIcon.LOG,
    ".test": AsciiIcon.TEST,
    ".spec": AsciiIcon.TEST,
    # Temporary
    ".tmp": AsciiIcon.TEMP,
    ".temp": AsciiIcon.TEMP,
    ".swp": AsciiIcon.TEMP,
    ".lock": AsciiIcon.LOCK,
}


Rotation = Literal["90", "180", "270", 90, 180, 270, "-90", 1, 2, 3]
Flip = Literal["horizontal", "vertical", "horizontal,vertical"]


class AsciiIconMapping(TypedDict):
    icon: str
    color: str


ICONIFY_ICONS: Final[dict[str, AsciiIconMapping]] = {
    # Programming Languages - Main
    "py": {"icon": "logos:python", "color": "#3776AB"},
    "pyc": {"icon": "logos:python", "color": "#3776AB"},
    "pyx": {"icon": "logos:python", "color": "#3776AB"},
    "pyd": {"icon": "logos:python", "color": "#3776AB"},
    "pyi": {"icon": "logos:python", "color": "#3776AB"},
    "pyw": {"icon": "logos:python", "color": "#3776AB"},
    "js": {"icon": "logos:javascript", "color": "#F7DF1E"},
    "mjs": {"icon": "logos:javascript", "color": "#F7DF1E"},
    "cjs": {"icon": "logos:javascript", "color": "#F7DF1E"},
    "ts": {"icon": "logos:typescript-icon", "color": "#3178C6"},
    "tsx": {"icon": "logos:react", "color": "#61DAFB"},
    "jsx": {"icon": "logos:react", "color": "#61DAFB"},
    # Programming Languages - JVM
    "java": {"icon": "logos:java", "color": "#007396"},
    "class": {"icon": "logos:java", "color": "#007396"},
    "jar": {"icon": "logos:java", "color": "#007396"},
    "gradle": {"icon": "logos:gradle", "color": "#02303A"},
    "groovy": {"icon": "vscode-icons:file-type-groovy", "color": "#4298B8"},
    "kt": {"icon": "logos:kotlin", "color": "#7F52FF"},
    "kts": {"icon": "logos:kotlin", "color": "#7F52FF"},
    "scala": {"icon": "logos:scala", "color": "#DC322F"},
    "clj": {"icon": "logos:clojure", "color": "#5881D8"},
    # Programming Languages - C-family
    "c": {"icon": "logos:c", "color": "#A8B9CC"},
    "h": {"icon": "logos:c", "color": "#A8B9CC"},
    "cpp": {"icon": "logos:c-plusplus", "color": "#00599C"},
    "hpp": {"icon": "logos:c-plusplus", "color": "#00599C"},
    "cc": {"icon": "logos:c-plusplus", "color": "#00599C"},
    "hh": {"icon": "logos:c-plusplus", "color": "#00599C"},
    "cs": {"icon": "logos:c-sharp", "color": "#239120"},
    "csx": {"icon": "logos:c-sharp", "color": "#239120"},
    # Programming Languages - Other
    "go": {"icon": "logos:go", "color": "#00ADD8"},
    "rs": {"icon": "logos:rust", "color": "#000000"},
    "rb": {"icon": "logos:ruby", "color": "#CC342D"},
    "erb": {"icon": "logos:ruby", "color": "#CC342D"},
    "rake": {"icon": "logos:ruby", "color": "#CC342D"},
    "php": {"icon": "logos:php", "color": "#777BB4"},
    "swift": {"icon": "logos:swift", "color": "#FA7343"},
    "perl": {"icon": "logos:perl", "color": "#39457E"},
    "pl": {"icon": "logos:perl", "color": "#39457E"},
    "r": {"icon": "logos:r-lang", "color": "#276DC3"},
    "lua": {"icon": "logos:lua", "color": "#000080"},
    "ex": {"icon": "logos:elixir", "color": "#9B30FF"},
    "exs": {"icon": "logos:elixir", "color": "#9B30FF"},
    "erl": {"icon": "logos:erlang", "color": "#A90533"},
    "hrl": {"icon": "logos:erlang", "color": "#A90533"},
    "hs": {"icon": "logos:haskell-icon", "color": "#5D4F85"},
    "elm": {"icon": "logos:elm", "color": "#1293D8"},
    "f90": {"icon": "vscode-icons:file-type-fortran", "color": "#4D41B1"},
    "f95": {"icon": "vscode-icons:file-type-fortran", "color": "#4D41B1"},
    "jl": {"icon": "logos:julia", "color": "#9558B2"},
    # Web Technologies
    "html": {"icon": "logos:html-5", "color": "#E34F26"},
    "htm": {"icon": "logos:html-5", "color": "#E34F26"},
    "xhtml": {"icon": "logos:html-5", "color": "#E34F26"},
    "css": {"icon": "logos:css-3", "color": "#1572B6"},
    "scss": {"icon": "logos:sass", "color": "#CC6699"},
    "sass": {"icon": "logos:sass", "color": "#CC6699"},
    "less": {"icon": "logos:less", "color": "#1D365D"},
    "styl": {"icon": "logos:stylus", "color": "#333333"},
    "vue": {"icon": "logos:vue", "color": "#4FC08D"},
    "svelte": {"icon": "logos:svelte-icon", "color": "#FF3E00"},
    "astro": {"icon": "logos:astro", "color": "#FF5D01"},
    "liquid": {"icon": "vscode-icons:file-type-liquid", "color": "#7AB55C"},
    "pug": {"icon": "logos:pug", "color": "#A86454"},
    "jade": {"icon": "logos:pug", "color": "#A86454"},
    # Shell and Scripts
    "sh": {"icon": "logos:terminal", "color": "#4EAA25"},
    "bash": {"icon": "logos:bash-icon", "color": "#4EAA25"},
    "zsh": {"icon": "logos:terminal", "color": "#4EAA25"},
    "fish": {"icon": "logos:terminal", "color": "#4EAA25"},
    "ps1": {"icon": "vscode-icons:file-type-powershell", "color": "#5391FE"},
    "psm1": {"icon": "vscode-icons:file-type-powershell-psm", "color": "#5391FE"},
    "psd1": {"icon": "vscode-icons:file-type-powershell-psd", "color": "#5391FE"},
    "bat": {"icon": "vscode-icons:file-type-bat", "color": "#C1F12E"},
    "cmd": {"icon": "vscode-icons:file-type-bat", "color": "#C1F12E"},
    # Data Formats
    "json": {"icon": "vscode-icons:file-type-json", "color": "#000000"},
    "json5": {"icon": "vscode-icons:file-type-json", "color": "#000000"},
    "jsonc": {"icon": "vscode-icons:file-type-json", "color": "#000000"},
    "yaml": {"icon": "vscode-icons:file-type-yaml", "color": "#CB171E"},
    "yml": {"icon": "vscode-icons:file-type-yaml", "color": "#CB171E"},
    "xml": {"icon": "vscode-icons:file-type-xml", "color": "#0D47A1"},
    "plist": {"icon": "vscode-icons:file-type-xml", "color": "#0D47A1"},
    "csv": {"icon": "vscode-icons:file-type-csv", "color": "#217346"},
    "tsv": {"icon": "vscode-icons:file-type-csv", "color": "#217346"},
    "sql": {"icon": "vscode-icons:file-type-sql", "color": "#CC2927"},
    "sqlite": {"icon": "vscode-icons:file-type-sqlite", "color": "#0F80CC"},
    "db": {"icon": "vscode-icons:file-type-sql", "color": "#CC2927"},
    "graphql": {"icon": "logos:graphql", "color": "#E10098"},
    "gql": {"icon": "logos:graphql", "color": "#E10098"},
    # Documentation
    "md": {"icon": "logos:markdown", "color": "#000000"},
    "mdx": {"icon": "logos:markdown", "color": "#000000"},
    "rst": {"icon": "vscode-icons:file-type-rest", "color": "#000000"},
    "txt": {"icon": "vscode-icons:file-type-text", "color": "#000000"},
    "pdf": {"icon": "vscode-icons:file-type-pdf2", "color": "#FB1F1F"},
    "doc": {"icon": "vscode-icons:file-type-word", "color": "#2B579A"},
    "docx": {"icon": "vscode-icons:file-type-word", "color": "#2B579A"},
    "odt": {"icon": "vscode-icons:file-type-word", "color": "#2B579A"},
    "rtf": {"icon": "vscode-icons:file-type-word", "color": "#2B579A"},
    "tex": {"icon": "vscode-icons:file-type-tex", "color": "#3D6117"},
    "latex": {"icon": "vscode-icons:file-type-tex", "color": "#3D6117"},
    "wiki": {"icon": "vscode-icons:file-type-wikitext", "color": "#000000"},
    # Configuration Files
    "toml": {"icon": "vscode-icons:file-type-toml", "color": "#000000"},
    "ini": {"icon": "vscode-icons:file-type-config", "color": "#000000"},
    "conf": {"icon": "vscode-icons:file-type-config", "color": "#000000"},
    "cfg": {"icon": "vscode-icons:file-type-config", "color": "#000000"},
    "env": {"icon": "vscode-icons:file-type-dotenv", "color": "#000000"},
    "properties": {"icon": "vscode-icons:file-type-config", "color": "#000000"},
    "prop": {"icon": "vscode-icons:file-type-config", "color": "#000000"},
    "settings": {"icon": "vscode-icons:file-type-config", "color": "#000000"},
    "editorconfig": {"icon": "vscode-icons:file-type-editorconfig", "color": "#000000"},
    "babelrc": {"icon": "logos:babel", "color": "#F9DC3E"},
    "eslintrc": {"icon": "logos:eslint", "color": "#4B32C3"},
    "eslintignore": {"icon": "logos:eslint", "color": "#4B32C3"},
    "prettierrc": {"icon": "logos:prettier", "color": "#56B3B4"},
    "stylelintrc": {"icon": "logos:stylelint", "color": "#263238"},
    # Build and Package Files
    "dockerfile": {"icon": "logos:docker-icon", "color": "#2496ED"},
    "dockerignore": {"icon": "logos:docker-icon", "color": "#2496ED"},
    "vagrantfile": {"icon": "logos:vagrant", "color": "#1563FF"},
    "package.json": {"icon": "logos:npm-icon", "color": "#CB3837"},
    "package-lock.json": {"icon": "logos:npm-icon", "color": "#CB3837"},
    "yarn.lock": {"icon": "logos:yarn", "color": "#2C8EBB"},
    "requirements.txt": {"icon": "logos:python", "color": "#3776AB"},
    "pipfile": {"icon": "logos:python", "color": "#3776AB"},
    "pipfile.lock": {"icon": "logos:python", "color": "#3776AB"},
    "poetry.lock": {"icon": "vscode-icons:file-type-python", "color": "#3776AB"},
    "pyproject.toml": {"icon": "vscode-icons:file-type-python", "color": "#3776AB"},
    "setup.py": {"icon": "logos:python", "color": "#3776AB"},
    "cargo.toml": {"icon": "logos:rust", "color": "#000000"},
    "cargo.lock": {"icon": "logos:rust", "color": "#000000"},
    "gemfile": {"icon": "logos:ruby", "color": "#CC342D"},
    "gemfile.lock": {"icon": "logos:ruby", "color": "#CC342D"},
    "makefile": {"icon": "vscode-icons:file-type-makefile", "color": "#000000"},
    "cmake": {"icon": "vscode-icons:file-type-cmake", "color": "#064F8C"},
    "rakefile": {"icon": "logos:ruby", "color": "#CC342D"},
    # Version Control
    "git": {"icon": "logos:git-icon", "color": "#F05032"},
    "gitignore": {"icon": "logos:git-icon", "color": "#F05032"},
    "gitattributes": {"icon": "logos:git-icon", "color": "#F05032"},
    "gitmodules": {"icon": "logos:git-icon", "color": "#F05032"},
    "hg": {"icon": "logos:mercurial", "color": "#999999"},
    "hgignore": {"icon": "logos:mercurial", "color": "#999999"},
    "svn": {"icon": "vscode-icons:file-type-subversion", "color": "#809CC9"},
    # Images and Media
    "png": {"icon": "vscode-icons:file-type-image", "color": "#FFB13B"},
    "jpg": {"icon": "vscode-icons:file-type-image", "color": "#FFB13B"},
    "jpeg": {"icon": "vscode-icons:file-type-image", "color": "#FFB13B"},
    "gif": {"icon": "vscode-icons:file-type-image", "color": "#FFB13B"},
    "bmp": {"icon": "vscode-icons:file-type-image", "color": "#FFB13B"},
    "tiff": {"icon": "vscode-icons:file-type-image", "color": "#FFB13B"},
    "webp": {"icon": "vscode-icons:file-type-image", "color": "#FFB13B"},
    "svg": {"icon": "vscode-icons:file-type-svg", "color": "#FFB13B"},
    "ico": {"icon": "vscode-icons:file-type-favicon", "color": "#FFB13B"},
    "mp3": {"icon": "vscode-icons:file-type-audio", "color": "#FF8A65"},
    "wav": {"icon": "vscode-icons:file-type-audio", "color": "#FF8A65"},
    "ogg": {"icon": "vscode-icons:file-type-audio", "color": "#FF8A65"},
    "mp4": {"icon": "vscode-icons:file-type-video", "color": "#FF8A65"},
    "avi": {"icon": "vscode-icons:file-type-video", "color": "#FF8A65"},
    "mov": {"icon": "vscode-icons:file-type-video", "color": "#FF8A65"},
    "webm": {"icon": "vscode-icons:file-type-video", "color": "#FF8A65"},
    # Archives and Compression
    "zip": {"icon": "vscode-icons:file-type-zip", "color": "#FFA000"},
    "rar": {"icon": "vscode-icons:file-type-zip", "color": "#FFA000"},
    "7z": {"icon": "vscode-icons:file-type-zip", "color": "#FFA000"},
    "tar": {"icon": "vscode-icons:file-type-zip", "color": "#FFA000"},
    "gz": {"icon": "vscode-icons:file-type-zip", "color": "#FFA000"},
    "bz2": {"icon": "vscode-icons:file-type-zip", "color": "#FFA000"},
    "xz": {"icon": "vscode-icons:file-type-zip", "color": "#FFA000"},
    "iso": {"icon": "vscode-icons:file-type-binary", "color": "#FFA000"},
    # Fonts
    "ttf": {"icon": "vscode-icons:file-type-font", "color": "#FF5252"},
    "otf": {"icon": "vscode-icons:file-type-font", "color": "#FF5252"},
    "woff": {"icon": "vscode-icons:file-type-font", "color": "#FF5252"},
    "woff2": {"icon": "vscode-icons:file-type-font", "color": "#FF5252"},
    "eot": {"icon": "vscode-icons:file-type-font", "color": "#FF5252"},
    # 3D and Design
    "blend": {"icon": "logos:blender", "color": "#F5792A"},
    "obj": {"icon": "carbon:cube", "color": "#3B3B3B"},
    "stl": {"icon": "carbon:cube", "color": "#3B3B3B"},
    "fbx": {"icon": "carbon:cube", "color": "#3B3B3B"},
    "dae": {"icon": "carbon:cube", "color": "#3B3B3B"},
    "3ds": {"icon": "carbon:cube", "color": "#3B3B3B"},
    "psd": {"icon": "logos:adobe-photoshop", "color": "#31A8FF"},
    "ai": {"icon": "logos:adobe-illustrator", "color": "#FF9A00"},
    "sketch": {"icon": "logos:sketch", "color": "#F7B500"},
    "fig": {"icon": "logos:figma", "color": "#F24E1E"},
    # Others
    "lock": {"icon": "carbon:locked", "color": "#000000"},
    "log": {"icon": "vscode-icons:file-type-log", "color": "#000000"},
    "bak": {"icon": "carbon:data-backup", "color": "#000000"},
    "tmp": {"icon": "carbon:document-blank", "color": "#000000"},
    "swp": {"icon": "carbon:document-blank", "color": "#000000"},
    "desktop": {"icon": "logos:linux-tux", "color": "#000000"},
}


def get_path_icon(path: str | os.PathLike[str]) -> str:
    """Get the icon mapping for a given file path or directory.

    Args:
        path: Path to the file or directory

    Returns:
        iconify icon slug
    """
    from upathtools import to_upath

    path_obj = to_upath(path)

    # Handle directories
    if path_obj.is_dir():
        return {"icon": "vscode-icons:default-folder", "color": "#90A4AE"}["icon"]

    # Special cases for specific filenames
    if (name := path_obj.name.lower().removeprefix(".")) in ICONIFY_ICONS:
        return ICONIFY_ICONS[name]["icon"]

    # Handle files by extension
    extension = path_obj.suffix.lower().lstrip(".")
    return ICONIFY_ICONS.get(extension, {"icon": "vscode-icons:default-file", "color": "#000000"})[
        "icon"
    ]


def get_favicon(
    url: str,
    provider: Literal[
        "google", "duckduckgo", "iconhorse", "yandex", "favicon_io", "favicon_ninja"
    ] = "duckduckgo",
    size: int = 32,
) -> str:
    """Return a favicon URL for the given URL.

    Args:
        url: The URL to get the favicon for.
        provider: The provider to use for the favicon.
        size: Size of the favicon in pixels (not supported by all providers)
    """
    from urllib.parse import urlparse

    # Parse the URL to get the domain
    domain = urlparse(url).netloc or url

    match provider:
        case "google":
            return f"https://www.google.com/s2/favicons?domain={domain}&sz={size}"
        case "duckduckgo":
            return f"https://icons.duckduckgo.com/ip3/{domain}.ico"
        case "iconhorse":
            return f"https://icon.horse/icon/{domain}?size={size}"
        case "yandex":
            # Yandex supports sizes: 16, 32, 76, 120, 180, 192, 256
            valid_sizes = [16, 32, 76, 120, 180, 192, 256]
            closest_size = min(valid_sizes, key=lambda x: abs(x - size))
            return f"https://favicon.yandex.net/favicon/{domain}?size={closest_size}"
        case "favicon_io":
            return f"https://favicon.io/favicon/{domain}"
        case "favicon_ninja":
            return f"https://favicon.ninja/icon?url={domain}&size={size}"
        case _:
            msg = f"Invalid provider: {provider}"
            raise ValueError(msg)


def get_icon_svg(
    icon: str,
    color: str | None = None,
    height: str | int | None = None,
    width: str | int | None = None,
    flip: Flip | None = None,
    rotate: Rotation | None = None,
    box: bool | None = None,
) -> str:
    """Return svg for given pyconify icon key.

    Key should look like "mdi:file"
    For compatibility, this method also supports compatibility for
    emoji-slugs (":material-file:") as well as material-paths ("material/file")

    If no icon group is supplied as part of the string, mdi is assumed as group.

    When passing a string with "|" delimiters, the returned string will contain multiple
    icons.

    Args:
        icon: Pyconify icon name
        color: Icon color. Replaces currentColor with specific color, resulting in icon
               with hardcoded palette.
        height: Icon height. If only one dimension is specified, such as height, other
                dimension will be automatically set to match it.
        width: Icon width. If only one dimension is specified, such as height, other
               dimension will be automatically set to match it.
        flip: Flip icon.
        rotate: Rotate icon. If an integer is provided, it is assumed to be in degrees.
        box: Adds an empty rectangle to SVG that matches the icon's viewBox. It is needed
            when importing SVG to various UI design tools that ignore viewBox. Those
            tools, such as Sketch, create layer groups that automatically resize to fit
            content. Icons usually have empty pixels around icon, so such software crops
            those empty pixels and icon's group ends up being smaller than actual icon,
            making it harder to align it in design.

    Example:
        ``` py
        get_icon_svg("file")  # implicit mdi group
        get_icon_svg("mdi:file")  # pyconify key
        get_icon_svg("material/file")  # Material-style path
        get_icon_svg(":material-file:")  # material-style emoji slug
        get_icon_svg("mdi:file|:material-file:")  # returns a string with two svgs
        ```
    """
    label = ""
    for splitted in icon.split("|"):
        key = get_pyconify_key(splitted)
        from pycons.iconify import api

        label += api.svg(
            key,
            color=color,
            height=height,
            width=width,
            flip=flip,
            rotate=rotate,
            box=box,
        ).decode()
    return label


def get_pyconify_key(icon: str) -> str:
    """Convert given string to a pyconify key.

    Converts the keys from MkDocs-Material ("material/sth" or ":material-sth:")
    to their pyconify equivalent.

    Args:
        icon: The string which should be converted to a pyconify key.
    """
    icon = icon.strip()
    is_slug = icon.startswith(":")
    for k, v in icons.PYCONIFY_TO_PREFIXES.items():
        icon = icon.replace(f"{v.replace('-', '/')}/", f"{k}:")
    icon = icon.strip(":")
    if (count := icon.count(":")) > 0:
        return icon.replace(":", "-", count - 1)
    # Set names can start with the name of another set: "fluent", "fluent-emoji"
    keys = [
        f"{collection}:{icon.removeprefix(f'{prefix}-')}"
        for collection, prefixes in icons._get_collection_map().items()
        for prefix in prefixes
        if icon.startswith(f"{prefix}-")
    ]
    keys.sort(key=len)
    default = f"mdi:{icon}"
    if keys and not is_slug and icons._get_slug_keys().get(f":mdi-{icon}:") == default:
        return default
    if len(keys) > 1:
        return icons._get_slug_keys().get(f":{icon}:", keys[0])
    return keys[0] if keys else default


def get_path_ascii_icon(path: AnyPath) -> str:
    """Get an ASCII icon for a given file path based on its type.

    Args:
        path: File path as string or Path object

    Returns:
        ASCII icon representing the file type
    """
    from upathtools import to_upath

    path_obj = to_upath(path)

    # Handle symbolic links
    if path_obj.is_symlink():
        return AsciiIcon.SYMLINK

    # Handle folders
    if path_obj.is_dir():
        return AsciiIcon.FOLDER

    # Handle hidden files (Unix-style)
    if path_obj.name.startswith("."):
        return EXTENSION_MAP.get(path_obj.name.lower(), AsciiIcon.HIDDEN)

    # Get extension and return corresponding icon or default
    extension = path_obj.suffix.lower()
    name_lower = path_obj.name.lower()

    # Check full filename for special cases
    if name_lower in EXTENSION_MAP:
        return EXTENSION_MAP[name_lower]

    return EXTENSION_MAP.get(extension, AsciiIcon.FILE)


if __name__ == "__main__":
    img = get_path_ascii_icon("test.md")
    print(img)
