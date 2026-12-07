"""API compatible de comandos/cálculos; implementación separada por responsabilidad."""

from __future__ import annotations
from axis.interaction import InteractionSurface
from axis.columnas.q import compute_q_table, _calc_q_direction
from axis.columnas.extremos import compute_slenderness, _calc_extreme_moments, _get_station_data
from axis.columnas.stability import compute_second_order
from axis.columnas.cm import compute_cm, _calc_cm_max
from axis.columnas.delta import compute_delta, _calc_pu_max, _calc_ei, _calc_pc, _calc_delta
from axis.columnas.forces import compute_final_forces
from axis.columnas.capacity import compute_nominal_moments, _get_mn
from axis.columnas.seismic import compute_seismic_states
from axis.columnas.verification import compute_pm_verification, _ratio_float, compute_pm_summary
