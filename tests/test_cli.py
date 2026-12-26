import pytest
from typer.testing import CliRunner

import jinjarope
from jinjarope import cli


def test_render_with_cli():
    runner = CliRunner()
    result = runner.invoke(
        cli.cli,
        [
            "-i",
            "file://tests/testresources/testfile.jinja",
            "-j",
            "src/jinjarope/resources/tests.toml",
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    assert "CONTENT!" in result.output


def test_render_without_jinja_file(tmp_path):
    template = tmp_path / "hello.jinja"
    template.write_text("{{ 1 + 1 }}")
    result = CliRunner().invoke(cli.cli, ["-i", str(template)], catch_exceptions=False)
    assert result.exit_code == 0
    assert result.output == "2\n"


def test_undefined_option_overrides_jinja_file(tmp_path):
    template = tmp_path / "template.jinja"
    template.write_text("x{{ missing }}y")
    config = tmp_path / "config.toml"
    config.write_text('[config]\nundefined = "lax"\n')
    runner = CliRunner()
    args = ["-i", str(template), "-j", str(config)]

    result = runner.invoke(cli.cli, args, catch_exceptions=False)
    assert result.output == "xy\n"
    with pytest.raises(jinjarope.TemplateRenderError):
        runner.invoke(cli.cli, [*args, "-u", "strict"], catch_exceptions=False)
    # Without a setting in a file, the environment's default (strict) applies.
    with pytest.raises(jinjarope.TemplateRenderError):
        runner.invoke(cli.cli, args[:2], catch_exceptions=False)


def test_wrong_options_give_short_errors(tmp_path):
    template = tmp_path / "template.jinja"
    template.write_text("{{ x }}")
    config = tmp_path / "config.toml"
    config.touch()
    for args in (["-j", str(config)], ["-i", str(template), "-u", "loose"]):
        result = CliRunner().invoke(cli.cli, args, env={"COLUMNS": "200"})
        assert result.exit_code == 2  # noqa: PLR2004
        assert "-u" in result.output or "-i" in result.output
        assert isinstance(result.exception, SystemExit)


if __name__ == "__main__":
    pytest.main([__file__])


@pytest.mark.parametrize("flag", ["--trim-blocks", "-t", "--no-trim-blocks"])
def test_trim_blocks_override(tmp_path, flag):
    template = tmp_path / "trim.jinja"
    template.write_text("{% if true %}\nhello{% endif %}")
    config = tmp_path / "config.toml"
    config.write_text(f"[config]\ntrim_blocks = {str(flag == '--no-trim-blocks').lower()}\n")
    args = ["-i", str(template), "-j", str(config), flag]
    result = CliRunner().invoke(cli.cli, args, catch_exceptions=False)
    assert result.exit_code == 0
    assert result.output == ("\nhello\n" if flag == "--no-trim-blocks" else "hello\n")
