import sys

import pytest

import jinjarope
from jinjarope import envglobals


PRINT_ARGS = "import sys; print(sys.argv[1:])"


@pytest.fixture(autouse=True)
def _empty_cache(monkeypatch):
    monkeypatch.setattr(envglobals, "_cache", {})


@pytest.mark.parametrize("arg", ["a b", "", "it's", "$HOME", "*", "a; b", "a | b", "a\nb", '"'])
def test_list_arguments_are_passed_as_they_are(arg: str):
    env = jinjarope.Environment()
    result = env.render_string(
        "{{ [python, '-c', code, arg, 'last'] | check_output }}",
        python=sys.executable,
        code=PRINT_ARGS,
        arg=arg,
    )
    assert result == repr([arg, "last"])


def test_string_is_a_shell_command_line():
    output = envglobals.get_output_from_call("echo first && echo second")
    assert output.split() == ["first", "second"]  # cmd.exe prints the space before `&&`


def test_empty_call():
    assert envglobals.get_output_from_call([]) is None
    assert envglobals.get_output_from_call("") is None


def test_cache_distinguishes_arguments():
    calls = [["a b"], ["a", "b"]]
    for _ in range(2):
        for args in calls:
            call = [sys.executable, "-c", PRINT_ARGS, *args]
            assert envglobals.get_output_from_call(call, use_cache=True) == repr(args)
