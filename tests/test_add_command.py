import click
import pytest
from click.testing import CliRunner

from click_groups import GroupedGroup


@pytest.fixture(scope="function")
def runner():
    return CliRunner()


def _make_command(name, help_text):
    @click.command(name, help=help_text)
    def cmd():
        click.echo(name)

    return cmd


@click.group(cls=GroupedGroup)
def cli():
    """Run commands."""


cli.add_command(_make_command("plain", "Plain command."))
cli.add_command(_make_command("late", "Late command."), priority=0)
cli.add_command(_make_command("util", "Utility command."), help_group="Utility", help_group_priority=0)
cli.add_command(_make_command("original", "Renamed command."), name="renamed", help_group="Utility", aliases=["rn"])
cli.add_command(click.Command("secret", hidden=True))


@cli.group(help_group="Groups", help_group_priority=5, priority=2)
def second():
    """Second group."""


@cli.group(help_group="Groups", priority=1)
def first():
    """First group."""


TEST_HELP = """Usage: cli [OPTIONS] COMMAND [ARGS]...

  Run commands.

Options:
  --help  Show this message and exit.

Utility:
  util          Utility command.
  renamed (rn)  Renamed command.

Commands:
  late   Late command.
  plain  Plain command.

Groups:
  first   First group.
  second  Second group.
"""


def test_help(runner):
    result = runner.invoke(cli)
    assert result.output == TEST_HELP


@pytest.mark.parametrize("name", ["renamed", "rn"])
def test_renamed_command(runner, name):
    result = runner.invoke(cli, [name])
    assert result.output == "original\n"


def test_hidden_command_runs(runner):
    result = runner.invoke(cli, ["secret"])
    assert result.exit_code == 0


def test_subgroup_defaults_to_grouped_group():
    assert isinstance(first, GroupedGroup)
