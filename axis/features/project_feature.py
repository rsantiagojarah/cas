"""Descriptor ligero: project."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="project",
    essential=True,
    commands=(
        CommandSpec("new", "axis.cli.handlers:handle_new"),
        CommandSpec("use", "axis.cli.handlers:handle_use"),
        CommandSpec("tree", "axis.cli.handlers:handle_tree"),
        CommandSpec("info", "axis.cli.handlers:handle_info"),
        CommandSpec("list-projects", "axis.cli.handlers:handle_list_projects"),
        CommandSpec("help", "axis.cli.handlers:handle_help"),
        CommandSpec(("sessions", "ls"), "axis.cli.handlers:handle_sessions_ls"),
        CommandSpec("resume", "axis.cli.handlers:handle_resume"),
        CommandSpec("modules", "axis.cli.feature_commands:feature_status"),
    ),
    operations=(),
)
