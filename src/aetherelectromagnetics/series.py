"""Chart-ready native diagnostics; no invented samples or incompatible units."""
import numpy as np

def diagnostic_series(run):
    a=run.arrays
    result={}
    def add(key,label,x,unit,ys):
        if x not in a:return
        t=np.asarray(a[x])
        if t.ndim!=1 or len(t)<2:return
        entries=[]
        for name,title,yunit in ys:
            if name in a and a[name].shape==t.shape:
                entries.append({"label":title,"unit":yunit,"values":[float(v) if np.isfinite(v) else None for v in a[name]]})
        if entries:result[key]={"label":label,"time_s":t.tolist(),"x_unit":unit,"series":entries}
    for suffix,u in (("J_m","J/m"),("J_m2","J/m²")):
        add("energy-"+suffix,"Energy, work and loss","diagnostic_time_s","s",[(k+suffix,l,u) for k,l in (("modified_energy_","Modified energy"),("source_work_","Source work"),("joule_","Joule loss"))])
        add("closure-"+suffix,"Discrete energy closure","diagnostic_time_s","s",[("closure_"+suffix,"Closure residual",u)])
    add("axis","Current-loop axis comparison","loop_axis_z_m","m",[("loop_axis_exact_T","Analytic axis","T"),("loop_axis_numeric_T","Polygon quadrature","T")])
    add("mode","Discrete mode comparison","time_E_s","s",[("mode_probe_reference_V_m","Discrete reference","V/m"),("mode_probe_actual_V_m","Yee sample","V/m")])
    add("flux","Closed surface flux convergence","flux_orders","quadrature order",[("flux_C","D flux","C")])
    add("flux-error","Closed surface absolute error","flux_orders","quadrature order",[("flux_abs_error_C","Absolute error","C")])
    add("loop-refinement","Polygon quadrature convergence","loop_refinement_segments","segments",[("loop_refinement_relative_l2","Relative L2 error","1")])
    add("loop-far-field","Magnetic dipole approximation","loop_far_distance_m","m",[("loop_far_relative_error","Relative axis error","1")])
    add("polarization","Analytic polarization at origin","polarization_time_s","s",[("polarization_E_u_V_m","E along u","V/m"),("polarization_E_v_V_m","E along v","V/m")])
    add("dipole-far-field","Electric dipole far-field error","dipole_far_distance_m","m",[("dipole_far_relative_error","Relative E error","1")])
    return result
