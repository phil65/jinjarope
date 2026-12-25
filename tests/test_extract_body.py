import pytest

from jinjarope import textfilters


@pytest.mark.parametrize(
    ("source", "body"),
    [
        ("def f():\n    a = 1\n    return a", "    a = 1\n    return a"),
        ("async def f():\n    await g()", "    await g()"),
        ("def f():  # comment\n    # another\n    return 1", "    # another\n    return 1"),
        ("def f(): return 1", "return 1"),
        ("def f(): a = 1; return {a: 2}", "a = 1; return {a: 2}"),
        ("@deco(\n    1,\n)\n@other\ndef f():\n    return 2", "    return 2"),
        ("def f(\n    a: int = 1,\n    b=lambda: 1,\n) -> dict[str, int]:\n    pass", "    pass"),
        ("def f():\n    @wraps(f)\n    def g(): ...", "    @wraps(f)\n    def g(): ..."),
        ("    def method(self):\n        x: int = 1\n", "        x: int = 1"),
        ("class A(B):\n    @property\n    def x(self): ...", "    @property\n    def x(self): ..."),
        ("fn = lambda x: x + 1", "x + 1"),
    ],
)
def test_extract_body(source: str, body: str):
    assert textfilters.extract_body(source) == body
