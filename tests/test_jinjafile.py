import pytest

import jinjarope


def test_loading_filters():
    file = jinjarope.JinjaFile("src/jinjarope/resources/filters.toml")
    assert isinstance(file.filters[0], jinjarope.JinjaItem)
    assert file.filters_dict


def test_loading_functions():
    file = jinjarope.JinjaFile("src/jinjarope/resources/functions.toml")
    assert isinstance(file.functions[0], jinjarope.JinjaItem)
    assert file.functions_dict


def test_loading_tests():
    file = jinjarope.JinjaFile("src/jinjarope/resources/tests.toml")
    assert isinstance(file.tests[0], jinjarope.JinjaItem)
    assert file.tests_dict


def test_loading_config():
    file = jinjarope.JinjaFile("tests/testresources/testconfig.toml")
    assert file.envconfig.trim_blocks


def test_loading_partial_config_keeps_other_settings(tmp_path):
    first = tmp_path / "first.toml"
    first.write_text(
        '[config]\nvariable_start_string = "[["\nvariable_end_string = "]]"\nundefined = "lax"\n'
    )
    second = tmp_path / "second.toml"
    second.write_text("[config]\nlstrip_blocks = true\n")
    env = jinjarope.Environment(trim_blocks=False, keep_trailing_newline=True)
    env.load_jinja_file(first)
    env.load_jinja_file(second)
    assert env.render_string("[[ 1 + 1 ]]\n") == "2\n"
    assert env.undefined == "lax"
    assert env.trim_blocks is False
    assert env.lstrip_blocks is True


def test_loading_unknown_config_option(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("[config]\nunknown = true\n")
    with pytest.raises(TypeError, match="unknown"):
        jinjarope.Environment().load_jinja_file(path)


def test_loading_loaders():
    env = jinjarope.Environment()
    env.load_jinja_file("tests/testresources/testconfig.toml")
    assert env.get_template("testfile.jinja").render()


if __name__ == "__main__":
    pytest.main([__file__])
