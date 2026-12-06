"""Core functionality."""

from __future__ import annotations

import typing as ty

import click

DEFAULT_HELP_GROUP = "Commands"

CommandT = ty.TypeVar("CommandT", bound=click.Command)


class GroupedGroup(click.Group):
    """Override click group to enable ordering, grouping and aliasing of commands.

    See: https://stackoverflow.com/questions/47972638/how-can-i-define-the-order-of-click-sub-commands-in-help
    See: https://stackoverflow.com/questions/57066951/divide-click-commands-into-sections-in-cli-documentation
    """

    def __init__(self, *args: ty.Any, **kwargs: ty.Any) -> None:
        # priority of each command
        self.priorities: dict[str, int] = {}
        # list of commands in each help group
        self.help_groups: dict[str, list[str]] = {}
        # priority of each help group
        self.help_groups_priority: dict[str, int] = {}
        # aliases of each command
        self.command_to_alias: dict[str, list[str]] = {}
        # command that each alias points to
        self.alias_to_command: dict[str, str] = {}
        super().__init__(*args, **kwargs)

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        """Return the command registered under `cmd_name`, which can also be an alias."""
        return super().get_command(ctx, self.resolve_alias(cmd_name))

    def resolve_alias(self, cmd_name: str) -> str:
        """Return the command name that `cmd_name` is an alias of, or `cmd_name` if it is not an alias."""
        return self.alias_to_command.get(cmd_name, cmd_name)

    def list_commands(self, ctx: click.Context) -> list[str]:
        """Return command names ordered by priority, then by name."""
        return sorted(super().list_commands(ctx), key=lambda name: (self.priorities.get(name, 1), name))

    def sort_commands_with_help(self, commands_with_help: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Sort (name, help) rows by command priority."""
        return sorted(
            commands_with_help, key=lambda x: self.priorities[x[0] if " (" not in x[0] else x[0].split(" (")[0]]
        )

    def add_command(
        self,
        cmd: click.Command,
        name: str | None = None,
        priority: int | None = None,
        help_group: str | None = None,
        help_group_priority: int | None = None,
        aliases: list[str] | None = None,
    ) -> None:
        """Add a command, optionally setting its priority, help group and aliases.

        Commands added without any of these are put in the default help group with priority 1.
        """
        super().add_command(cmd, name)
        if priority is None and help_group is None and help_group_priority is None and not aliases:
            return  # registered with defaults by `_update_extras`, or by the `command`/`group` decorators
        self._register(
            name or cmd.name,
            priority if priority is not None else 1,
            help_group or DEFAULT_HELP_GROUP,
            help_group_priority,
            aliases,
        )

    def command(  # type: ignore[override, unused-ignore]
        self,
        *args: ty.Any,
        priority: int = 1,
        help_group: str = DEFAULT_HELP_GROUP,
        help_group_priority: int | None = None,
        aliases: list[str] | None = None,
        **kwargs: ty.Any,
    ) -> ty.Callable[[ty.Callable[..., ty.Any]], click.Command]:
        """Return a decorator that creates a command, with extra priority, help group and aliases options."""
        decorator: ty.Callable[[ty.Callable[..., ty.Any]], click.Command] = super().command(*args, **kwargs)
        return self._with_extras(decorator, priority, help_group, help_group_priority, aliases)

    def group(  # type: ignore[override, unused-ignore]
        self,
        *args: ty.Any,
        priority: int = 1,
        help_group: str = DEFAULT_HELP_GROUP,
        help_group_priority: int | None = None,
        aliases: list[str] | None = None,
        **kwargs: ty.Any,
    ) -> ty.Callable[[ty.Callable[..., ty.Any]], click.Group]:
        """Return a decorator that creates a sub-group, with extra priority, help group and aliases options.

        The sub-group is a `GroupedGroup` unless `cls` is given.
        """
        kwargs.setdefault("cls", GroupedGroup)
        decorator: ty.Callable[[ty.Callable[..., ty.Any]], click.Group] = super().group(*args, **kwargs)
        return self._with_extras(decorator, priority, help_group, help_group_priority, aliases)

    def _with_extras(
        self,
        decorator: ty.Callable[[ty.Callable[..., ty.Any]], CommandT],
        priority: int,
        help_group: str,
        help_group_priority: int | None,
        aliases: list[str] | None,
    ) -> ty.Callable[[ty.Callable[..., ty.Any]], CommandT]:
        """Wrap a click decorator so that the command it creates is registered with the extra options."""

        def _decorator(f: ty.Callable[..., ty.Any]) -> CommandT:
            cmd = decorator(f)
            self._register(cmd.name, priority, help_group, help_group_priority, aliases)
            return cmd

        return _decorator

    def _register(
        self,
        name: str | None,
        priority: int,
        help_group: str,
        help_group_priority: int | None,
        aliases: list[str] | None,
    ) -> None:
        """Record the priority, help group and aliases of a command."""
        if name is None:
            raise TypeError("Command has no name.")
        self.priorities[name] = priority
        names = self.help_groups.setdefault(help_group, [])
        if name not in names:
            names.append(name)
        if help_group_priority is not None:
            self.help_groups_priority[help_group] = help_group_priority
        else:
            self.help_groups_priority.setdefault(help_group, 1)
        if aliases:
            self.command_to_alias[name] = aliases
            for alias in aliases:
                self.alias_to_command[alias] = name

    def _update_extras(self) -> None:
        """Register commands that were added without any extra options in the default help group."""
        registered = {name for names in self.help_groups.values() for name in names}
        for name in self.commands:
            if name not in registered:
                self._register(name, 1, DEFAULT_HELP_GROUP, None, None)

    def format_commands(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        """Write the commands to the help page, split into help groups."""
        self._update_extras()

        max_len = max((len(name) for name in self.list_commands(ctx)), default=0)
        limit = formatter.width - 6 - max_len
        for help_group in sorted(self.help_groups, key=lambda x: self.help_groups_priority[x]):
            rows = []
            for name in self.help_groups[help_group]:
                cmd = self.get_command(ctx, name)
                if cmd is None or cmd.hidden:
                    continue
                label = name
                if name in self.command_to_alias:
                    label = f"{name} ({','.join(sorted(self.command_to_alias[name]))})"
                rows.append((label, cmd.get_short_help_str(limit)))

            if rows:
                with formatter.section(help_group):
                    formatter.write_dl(self.sort_commands_with_help(rows))
