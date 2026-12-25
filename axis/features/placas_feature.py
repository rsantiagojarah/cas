"""Descriptor del flujo CAD, fibras y diseño masivo de placas."""

from axis.core.contracts import CommandSpec, FeatureSpec

FEATURE = FeatureSpec(
    name="placas",
    requires=("muros",),
    commands=(
        CommandSpec("muros", "axis.cli.plate_commands:handle_plates"),
        CommandSpec("placas", "axis.cli.plate_commands:handle_plates"),
    ),
)
