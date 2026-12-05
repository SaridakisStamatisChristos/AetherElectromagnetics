"""Explicit output availability contract. Native diagnostics are never discarded for display selection."""
import numpy as np
from .validation import DomainError
ALIASES={"phi":("phi_V",),"D_faces":("D_x_C_m2","D_y_C_m2"),"E_centers":("E_x_V_m","E_y_V_m"),
         "charge_balance":("global_balance","normalized_global_balance"),"capacitance_per_m":("capacitance_F_m",)}
def _requested(names):
    for name in names:
        yield from ALIASES.get(name,(name,))
def check_output_requests(project,result):
    missing=[]
    for name in _requested(project.outputs.fields):
        if not isinstance(result.get(name),np.ndarray):missing.append(name)
    for name in _requested(project.outputs.diagnostics):
        if name not in result or isinstance(result[name],np.ndarray) or result[name] is None:missing.append(name)
    if missing:raise DomainError("requested outputs unavailable for this experiment: "+", ".join(sorted(set(missing))))

COMMON_FIELDS={"x_m","y_m","valid","phi_V","E_V_m","D_C_m2","B_T","H_A_m"}
STATIC_FIELDS={"x_m","y_m","x_face_m","y_face_m","x_internal_face_m","y_internal_face_m","residual","material_coefficient","source_density"}
WAVE_FIELDS={"x_E_m","time_E_s","time_H_s","diagnostic_time_s","eps_F_m","sigma_S_m","joule_density_J_m3","mode_probe_actual_V_m","mode_probe_reference_V_m"}
FIELDS={
    "coulomb":COMMON_FIELDS-{"B_T","H_A_m"}|{"external_force_N","external_force_valid","dipole_far_phi_V","dipole_far_E_V_m","dipole_far_valid","dipole_far_distance_m","dipole_far_relative_error","flux_orders","flux_C","flux_abs_error_C","fieldline_vertices_m","fieldline_offsets"},
    "uniform_e":COMMON_FIELDS-{"B_T","H_A_m"}|{"fieldline_vertices_m","fieldline_offsets"},
    "ideal_plates":COMMON_FIELDS-{"B_T","H_A_m"},
    "wire":{"B_T","H_A_m","valid","x_m","y_m"},
    "uniform_b":{"B_T","H_A_m","valid","x_m","y_m"},
    "loop":{"B_T","H_A_m","valid","x_m","y_m","loop_axis_z_m","loop_axis_exact_T","loop_axis_numeric_T","loop_axis_numeric_valid","loop_refinement_segments","loop_refinement_relative_l2","loop_far_distance_m","loop_far_relative_error"},
    "plane_wave":{"E_V_m","H_A_m","x_m","y_m","valid","basis","Ehat","Hhat","average_S_W_m2","polarization_time_s","polarization_E_u_V_m","polarization_E_v_V_m"},
    "interface":{"x_m","E_y_V_m","H_z_A_m"},
    "electrostatic_fv2d":STATIC_FIELDS|{"phi_V","D_x_C_m2","D_y_C_m2","E_x_V_m","E_y_V_m","phi_reference_V","phi_error_V","E_interface_x_left_V_m","E_interface_x_right_V_m","E_interface_y_lower_V_m","E_interface_y_upper_V_m"},
    "magnetostatic_az2d":STATIC_FIELDS|{"A_z_T_m","H_x_A_m","H_y_A_m","B_x_T","B_y_T","B_x_compatible_T","B_y_compatible_T","div_B_T_m","compatible_A_z_T_m","A_z_reference_T_m","A_z_error_T_m","B_interface_x_left_T","B_interface_x_right_T","B_interface_y_lower_T","B_interface_y_upper_T"},
    "yee1d":WAVE_FIELDS|{"x_H_m","E_y_V_m","H_z_A_m","mu_H_m","modified_energy_J_m2","source_work_J_m2","joule_J_m2","closure_J_m2","boundary_energy_flux_J_m2"},
    "tmz2d":WAVE_FIELDS|{"y_E_m","x_Hy_m","y_Hx_m","E_z_V_m","H_x_A_m","H_y_A_m","mu_x_H_m","mu_y_H_m","modified_energy_J_m","source_work_J_m","joule_J_m","closure_J_m","boundary_energy_flux_J_m","max_div_B_T_m"},
}
def check_requested_fields(project):
    allowed=FIELDS[project.model.kind]
    names=set(_requested(project.outputs.fields))
    missing=names-allowed
    if missing:raise DomainError("unknown or incompatible requested native fields: "+", ".join(sorted(missing)))
    if any(not isinstance(n,str) or not n or len(n)>101 for n in project.outputs.diagnostics):raise DomainError("invalid requested diagnostic name")
    return sorted(allowed)
