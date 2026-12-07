from importlib.metadata import version as _metadata_version

from .compat import pass_context, pass_environment, pass_eval_context
from .configloaders import NestedDictLoader, TemplateFileLoader
from .engine import (
    BlockNotFoundError,
    TemplateEngine,
    TemplateError,
    TemplateNotFoundError,
    TemplateRenderError,
    TemplateSyntaxError,
    create_environment,
    get_engine_class,
)
from .envconfig import EnvConfig
from .environment import Environment, MiniJinjaEnvironment, Template
from .fsspecloaders import FsSpecFileSystemLoader, FsSpecProtocolPathLoader
from .jinjafile import JinjaFile, JinjaItem
from .loaderregistry import LoaderRegistry
from .loaders import (
    BaseLoader,
    ChoiceLoader,
    DictLoader,
    FileSystemLoader,
    FunctionLoader,
    LoaderMixin,
    PackageLoader,
    PrefixLoader,
    from_json as get_loader_from_json,
)
from .rewriteloader import RewriteLoader


registry = LoaderRegistry()

get_loader = registry.get_loader


def get_loader_cls_by_id(loader_id: str) -> type[BaseLoader]:
    from . import inspectfilters

    loaders = {i.ID: i for i in inspectfilters.list_subclasses(BaseLoader) if "ID" in i.__dict__}
    return loaders[loader_id]


__version__ = _metadata_version("jinjarope")

__all__ = [
    "BaseLoader",
    "BlockNotFoundError",
    "ChoiceLoader",
    "DictLoader",
    "EnvConfig",
    "Environment",
    "FileSystemLoader",
    "FsSpecFileSystemLoader",
    "FsSpecProtocolPathLoader",
    "FunctionLoader",
    "JinjaFile",
    "JinjaItem",
    "LoaderMixin",
    "MiniJinjaEnvironment",
    "NestedDictLoader",
    "PackageLoader",
    "PrefixLoader",
    "RewriteLoader",
    "Template",
    "TemplateEngine",
    "TemplateError",
    "TemplateFileLoader",
    "TemplateNotFoundError",
    "TemplateRenderError",
    "TemplateSyntaxError",
    "create_environment",
    "get_engine_class",
    "get_loader",
    "get_loader_from_json",
    "pass_context",
    "pass_environment",
    "pass_eval_context",
]
