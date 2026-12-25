import pytest

from jinjarope import iconfilters, icons


# Icon sets keep renamed icons as aliases, which are not part of the index.
ALIASES = {"logos:elixir", "vscode-icons:file-type-csv", "vscode-icons:file-type-makefile"}


@pytest.fixture(autouse=True)
def _offline_collections(monkeypatch):
    """The names of the icon sets, taken from the bundled index."""
    mapping = {entry["set"]: [entry["set"]] for entry in icons.load_icon_index().values()}
    for name, alias in icons.PYCONIFY_TO_PREFIXES.items():
        mapping[name].append(alias)
    monkeypatch.setattr(icons, "_get_collection_map", lambda: mapping)


@pytest.mark.parametrize(
    ("icon", "key"),
    [
        ("mdi:file", "mdi:file"),
        ("file", "mdi:file"),
        ("material/file", "mdi:file"),
        (":material-file:", "mdi:file"),
        (":mdi-light-switch:", "mdi:light-switch"),
        (":mdi-light-alarm:", "mdi-light:alarm"),
        (":material-symbols-home:", "material-symbols:home"),
        (":material-symbols-light-home:", "material-symbols-light:home"),
        (":simple-icons-python:", "simple-icons:python"),
        (":simple-python:", "simple-icons:python"),
        ("simple/python", "simple-icons:python"),
        (":fluent-emoji-cat:", "fluent-emoji:cat"),
        (":fluent-add-16-filled:", "fluent:add-16-filled"),
        (":fa-brands-github:", "fa-brands:github"),
        ("fontawesome/brands/github", "fa-brands:github"),
        (":fontawesome-solid-check:", "fa6-solid:check"),
        ("fa-check", "fa:check"),
        ("flag-outline", "mdi:flag-outline"),
        ("map-marker", "mdi:map-marker"),
        (":unknown-icon:", "mdi:unknown-icon"),
    ],
)
def test_get_pyconify_key(icon: str, key: str):
    assert iconfilters.get_pyconify_key(icon) == key


def test_get_pyconify_key_for_slugs_of_index():
    nested = ("mdi", "material-symbols", "simple", "fluent", "fa", "solar", "vscode")
    entries = [e for e in icons.load_icon_index().values() if e["set"].startswith(nested)]
    wrong = {
        entry["name"]: key
        for entry in entries[::25]
        if (key := iconfilters.get_pyconify_key(entry["name"])) != entry["path"]
    }
    assert not wrong


def test_icons_for_paths_exist():
    keys = {entry["path"] for entry in icons.load_icon_index().values()} | ALIASES
    missing = {k: v["icon"] for k, v in iconfilters.ICONIFY_ICONS.items() if v["icon"] not in keys}
    assert not missing


@pytest.mark.parametrize(
    ("name", "icon", "ascii_icon"),
    [
        (".gitignore", "logos:git-icon", iconfilters.AsciiIcon.GIT),
        (".env", "vscode-icons:file-type-dotenv", iconfilters.AsciiIcon.ENV),
        (".editorconfig", "vscode-icons:file-type-editorconfig", iconfilters.AsciiIcon.HIDDEN),
        (".unknown", "vscode-icons:default-file", iconfilters.AsciiIcon.HIDDEN),
        ("Dockerfile", "logos:docker-icon", iconfilters.AsciiIcon.FILE),
    ],
)
def test_path_icons_of_dotfiles(name: str, icon: str, ascii_icon: str):
    assert iconfilters.get_path_icon(name) == icon
    assert iconfilters.get_path_ascii_icon(name) == ascii_icon
