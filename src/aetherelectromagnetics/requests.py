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
