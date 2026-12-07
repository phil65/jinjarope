"""Undefined variable behaviour definitions for minijinja."""

from typing import Literal


UndefinedStr = Literal["silent", "strict", "lax"]
MiniJinjaUndefined = Literal["strict", "lenient", "chainable"]

UNDEFINED_BEHAVIOR: dict[UndefinedStr, MiniJinjaUndefined] = {
    "strict": "strict",
    "silent": "lenient",
    # lax renders anything undefined (also attributes of undefined values) as blank.
    "lax": "chainable",
}
