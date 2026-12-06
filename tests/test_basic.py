import click
import pytest
from click.testing import CliRunner

from click_groups import GroupedGroup


@pytest.fixture(scope="function")
def runner():
    return CliRunner()


@click.group(cls=GroupedGroup)
def cli():
    pass


@cli.command()
def foo():
    click.echo("foo")


TEST_HELP = """Usage: cli [OPTIONS] COMMAND [ARGS]...

Options:
  --help  Show this message and exit.

Commands:
  foo
"""


def test_help(runner):
    result = runner.invoke(cli)
    assert result.output == TEST_HELP


def test_foobar(runner):
    result = runner.invoke(cli, ["foo"])
    assert result.output == "foo\n"


TEST_INVALID = """Usage: cli [OPTIONS] COMMAND [ARGS]...
Try 'cli --help' for help.

Error: No such command 'bar'.
"""


def test_invalid(runner):
    result = runner.invoke(cli, ["bar"])
    assert result.output == TEST_INVALID
