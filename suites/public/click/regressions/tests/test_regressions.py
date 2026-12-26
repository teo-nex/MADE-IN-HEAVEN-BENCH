import click
from click.testing import CliRunner


def test_bug1_empty():
    @click.command()
    @click.option("--label", envvar="APP_LABEL", default="normal")
    def app(label):
        click.echo(repr(label))

    result = CliRunner().invoke(app, ["--label", ""], env={"APP_LABEL": "environment"})
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "''"


def test_bug2_context():
    @click.group(context_settings={"token_normalize_func": str.lower})
    def app():
        pass

    @app.command()
    @click.pass_context
    def show(ctx):
        click.echo("OK" if ctx.token_normalize_func is str.lower else "MISSING")

    result = CliRunner().invoke(app, ["show"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "OK"


def test_bug3_choice():
    @click.command()
    @click.argument("choice", type=click.Choice(["Straße", "Blue", "İzmir"], case_sensitive=False))
    def app(choice):
        click.echo(choice)

    result = CliRunner().invoke(app, ["STRASSE"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "Straße"


def test_bug4_option():
    @click.command(context_settings={"token_normalize_func": lambda name: name.lower().replace("_", "-")})
    @click.option("--file-name", "-F", required=True)
    def app(file_name):
        click.echo(file_name)

    result = CliRunner().invoke(app, ["--FILE_NAME", "value"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "value"


def test_bug5_help_wrap():
    @click.command()
    def app():
        """Intro paragraph.

        \b
        line one
        line two
        """
        pass

    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0, result.output
    assert "line one\n  line two" in result.output
