"""Fachada compatible de comandos de diagramas de interacción."""

from axis.cli.diagramas_catalog import handle_diagrama_add, handle_diagrama_list
from axis.cli.diagramas_plot import handle_diagrama_plot, resolve_plot_section
from axis.cli.diagramas_forces import read_plot_forces
from axis.cli.diagramas_check import handle_diagrama_check_pm
