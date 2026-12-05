"""Dispatch typed experiments to the actual numerical kernels."""
import numpy as np
from .models import Project,ScalarModel,Wave1D,Wave2D,aligned,validate_project
from .constants import EPS0,MU0
from .analytic import coulomb,uniform_e,wire,loop,uniform_b,plane_wave,interface,loop_axis,dipole_far,external_forces,ampere_circle,fieldline,magnetic_dipole_far,potential_gradient,parallel_plates
from .fv import electrostatic,magnetostatic
from .yee import yee1d,tmz2d,dispersion_1d,dispersion_tmz
from .validation import DomainError,unit
from .resources import project_estimate
from .diagnostics import fieldline_bundle,flux_convergence,pair_energy,fv_circulation

def _static(m):
    nx,ny=m.domain.cells
    material={a.id:a for a in m.materials}
    electric=m.kind=="electrostatic_fv2d"
    def coefficient(mat):
        return EPS0*mat.eps_r if electric else MU0*mat.mu_r
    k=np.full((nx,ny),coefficient(material[m.background_material]))
    for r in m.regions:
        i,j,I,J=aligned(r.bounds_m,m.domain)
        k[i:I,j:J]=coefficient(material[r.material_id])
    density=np.zeros_like(k)
    for s in m.sources:
        if s.kind=="uniform":
            density+=s.value
        elif s.kind=="rectangle":
            i,j,I,J=aligned(s.bounds_m,m.domain)
            density[i:I,j:J]+=s.value
        else:
            x=(np.arange(nx)+.5)/nx
            y=(np.arange(ny)+.5)/ny
            density+=s.value*np.sin(np.pi*x[:,None])*np.sin(np.pi*y[None,:])
    bc={}
    for side,b in m.boundaries.items():
        d=b.model_dump()
        key=next(k for k in d if k.startswith("value_"))
        bc[side]={"kind":"dirichlet" if b.kind in ("potential","vector_potential") else "neumann",
            "value":d[key],"label":b.label or side}
    fn=electrostatic if electric else magnetostatic
    a=fn(m.domain.length_m,m.domain.cells,k,density,bc,gauge=m.gauge,origin_m=m.domain.origin_m)
    if electric:
        keys=["phi_V","D_x_C_m2","D_y_C_m2","E_x_V_m","E_y_V_m","capacitance_F_m","energy_J_m",
            "E_interface_x_left_V_m","E_interface_x_right_V_m","E_interface_y_lower_V_m",
            "E_interface_y_upper_V_m"]
        a["electrode_charge_C_m"]=a["electrode_charge"]
        a["boundary_outward_C_m"]=a["boundary_outward"]
    else:
        keys=["A_z_T_m","H_x_A_m","H_y_A_m","B_x_T","B_y_T","B_x_compatible_T","B_y_compatible_T","div_B_T_m",
            "compatible_A_z_T_m","compatible_curl_method","energy_J_m"]
        a["boundary_outward_A"]=a["boundary_outward"]
        a["B_interface_x_left_T"]=a["H_y_A_m"][1:-1]*k[:-1]
        a["B_interface_x_right_T"]=a["H_y_A_m"][1:-1]*k[1:]
        a["B_interface_y_lower_T"]=a["H_x_A_m"][:,1:-1]*k[:,:-1]
        a["B_interface_y_upper_T"]=a["H_x_A_m"][:,1:-1]*k[:,1:]
        keys.extend(["B_interface_x_left_T","B_interface_x_right_T","B_interface_y_lower_T",
            "B_interface_y_upper_T"])
    result={k:a[k] for k in keys+["x_m","y_m","normalized_residual","residual_scale","residual",
        "global_balance","normalized_global_balance","pinned_row_residual","dx_m","dy_m"]}
    result["material_coefficient"]=k
    result["source_density"]=density
    ox,oy=m.domain.origin_m
    dx,dy=a["dx_m"],a["dy_m"]
    result.update(x_face_m=ox+np.arange(nx+1)*dx,y_face_m=oy+np.arange(ny+1)*dy,
                  x_internal_face_m=ox+np.arange(1,nx)*dx,y_internal_face_m=oy+np.arange(1,ny)*dy)
    result["realized_grid"]={"origin_m":[ox,oy],"cells":[nx,ny],"spacing_m":[dx,dy],"invariant_axis":"z"}
    result.update({k:v for k,v in a.items() if k.startswith(("electrode_charge_C","boundary_outward_"))})
    result["boundary_model"]="closed rectangular scalar finite volume; invariant z; center gradients reconstructed"
    if not electric:
        result["ampere_native"]=fv_circulation(result)
        result["magnetic_interface_method"]="native tangential H from scalar flux; sided tangential B=mu H; normal B from separate compatible curl"
    if m.sources and all(s.kind=="manufactured_sine" for s in m.sources) and not m.regions and all(b["kind"]=="dirichlet" and b["value"]==0 for b in bc.values()):
        lx,ly=m.domain.length_m
        w2=(np.pi/lx)**2+(np.pi/ly)**2
        factor=k.flat[0] if electric else 1/k.flat[0]
        ref=density/(factor*w2)
        key="phi_V" if electric else "A_z_T_m"
        error=result[key]-ref
        result["phi_reference_V" if electric else "A_z_reference_T_m"]=ref
        result["phi_error_V" if electric else "A_z_error_T_m"]=error
        norm=float(np.linalg.norm(ref))
        result["manufactured_relative_l2"]=float(np.linalg.norm(error)/norm) if norm else None
        result["manufactured_reference"]="continuous homogeneous sine solution sampled on native cell centers"
    return result

def _pulse(source,shape):
    if source is None:
        return None
    def current(t):
        result=np.zeros(shape)
        result[source.index]=source.amplitude_A_m2*np.exp(-.5*((t-source.center_s)/source.width_s)**2)
        return result
    return current

def _waves(m,cancel,progress,backend="numpy"):
    mat=m.material
    common=dict(steps=m.steps,stride=m.stride,dt=m.dt_s,safety=m.safety,mode=m.mode,cancel=cancel,
        progress=progress,backend=backend)
    if isinstance(m,Wave1D):
        shape=(m.intervals+(m.boundary=="pec"),)
        mats={a.id:a for a in (mat,*m.materials)}
        def sample(count,offset,attr,scale):
            i=np.arange(count)+offset
            a=np.full(count,getattr(mat,attr)*scale)
            for region in m.regions:
                l,h=np.rint(np.asarray(region.bounds_m)/m.length_m*m.intervals).astype(int)
                mask=(i>=l)&((i<h)|((h==m.intervals)&(i<=h)))
                a[mask]=getattr(mats[region.material_id],attr)*scale
            return a
        ep=sample(shape[0],0,"eps_r",EPS0)
        mu=sample(m.intervals,.5,"mu_r",MU0)
        sigma=sample(shape[0],0,"sigma_S_m",1.)
        result=yee1d(m.length_m,m.intervals,boundary=m.boundary,eps=ep,mu=mu,
                     sigma=sigma,E0=m.initial_E_V_m,current=_pulse(m.current,shape),**common)
        result.update(eps_F_m=ep,mu_H_m=mu,sigma_S_m=sigma)
        result["realized_grid"]={"length_m":m.length_m,"intervals":m.intervals,"dx_m":m.length_m/m.intervals,
            "native_placement":"E nodes / H half cells","dt_s":result["dt_s"]}
        if m.mode and m.current is None:
            t=result["time_E_s"]
            x=result["x_E_m"]
            k=(2 if m.boundary=="periodic" else 1)*np.pi*m.mode/m.length_m
            w=dispersion_1d(k,m.length_m/m.intervals,result["dt_s"],ep[0],mu[0])
            probe=int(np.argmax(abs(result["E_y_V_m"][0])))
            a=result["E_y_V_m"][:,probe]
            ref=np.cos(k*x[probe]-w*t) if m.boundary=="periodic" else np.sin(k*x[probe])*np.cos(w*t)
            cells_per_wavelength=(m.intervals/m.mode)*(1 if m.boundary=="periodic" else 2)
            result["cells_per_wavelength"]=cells_per_wavelength
            result["resolution_warning"]="Eigenmode: fewer than 20 cells per wavelength" if cells_per_wavelength<20 else "Eigenmode: at least 20 cells per wavelength"
            result.update(mode_probe_actual_V_m=a,mode_probe_reference_V_m=ref,mode_probe_x_m=float(x[probe]),
                          discrete_frequency_Hz=float(w/(2*np.pi)),
                              continuum_frequency_Hz=float(k/(2*np.pi*np.sqrt(ep[0]*mu[0]))),
                          mode_probe_max_error_V_m=float(np.max(abs(a-ref))))
        if m.current:
            shortest=2*np.pi*m.current.width_s/3/np.sqrt(np.max(ep)*np.max(mu))
            result["resolution_warning"]="Gaussian spectral width estimate: three angular standard deviations; fewer than 20 cells per wavelength" if shortest/(m.length_m/m.intervals)<20 else "Gaussian spectral width estimate: at least 20 cells per wavelength"
        return result
    nx,ny=m.intervals
    dx,dy=np.array(m.length_m)/m.intervals
    materials={a.id:a for a in (mat,*m.materials)}
    def sampled(xs,ys,attr,scale):
        a=np.full((len(xs),len(ys)),getattr(mat,attr)*scale)
        for r in m.regions:
            x,y,X,Y=np.rint(np.array(r.bounds_m)/[dx,dy,dx,dy]).astype(int)
            # Native integer and half-integer grid indices avoid floating boundary ambiguity.
            i=np.rint(2*xs/dx)/2
            j=np.rint(2*ys/dy)/2
            mask=((i>=x)&((i<X)|((X==nx)&(i<=X))))[:,None]&((j>=y)&((j<Y)|((Y==ny)&(j<=Y))))[None,:]
            a[mask]=getattr(materials[r.material_id],attr)*scale
        return a
    x=np.arange(nx+1)*dx
    y=np.arange(ny+1)*dy
    eps=sampled(x,y,"eps_r",EPS0)
    sigma=sampled(x,y,"sigma_S_m",1.)
    mux=sampled(x,y[:-1]+dy/2,"mu_r",MU0)
    muy=sampled(x[:-1]+dx/2,y,"mu_r",MU0)
    result=tmz2d(m.length_m,m.intervals,eps=eps,mu_x=mux,mu_y=muy,sigma=sigma,current=_pulse(m.current,(nx+1,
        ny+1)),**common)
    result["eps_F_m"]=eps
    result["sigma_S_m"]=sigma
    result["mu_x_H_m"]=mux
    result["mu_y_H_m"]=muy
    result["realized_grid"]={"length_m":list(m.length_m),"intervals":list(m.intervals),"spacing_m":[float(dx),
        float(dy)],"native_placement":"Ez nodes / Hx y-half / Hy x-half","dt_s":result["dt_s"],
        "boundary":"PEC"}
    if m.mode and m.current is None:
        t=result["time_E_s"]
        kx=np.pi*m.mode[0]/m.length_m[0]
        ky=np.pi*m.mode[1]/m.length_m[1]
        w=dispersion_tmz(kx,ky,dx,dy,result["dt_s"],eps.flat[0],mux.flat[0])
        i,j=np.unravel_index(np.argmax(abs(result["E_z_V_m"][0])),(nx+1,ny+1))
        a=result["E_z_V_m"][:,i,j]
        ref=np.sin(kx*x[i])*np.sin(ky*y[j])*np.cos(w*t)
        cells_per_wavelength=min(2*nx/m.mode[0],2*ny/m.mode[1])
        result["cells_per_wavelength"]=cells_per_wavelength
        result["resolution_warning"]="Eigenmode: fewer than 20 cells per shortest axial wavelength" if cells_per_wavelength<20 else "Eigenmode: at least 20 cells per shortest axial wavelength"
        result.update(mode_probe_actual_V_m=a,mode_probe_reference_V_m=ref,mode_probe_x_m=float(x[i]),
            mode_probe_y_m=float(y[j]),
                      discrete_frequency_Hz=float(w/(2*np.pi)),continuum_frequency_Hz=float(np.hypot(kx,
                          ky)/(2*np.pi*np.sqrt(eps.flat[0]*mux.flat[0]))),
                      mode_probe_max_error_V_m=float(np.max(abs(a-ref))))
    if m.current:
        shortest=2*np.pi*m.current.width_s/3/np.sqrt(np.max(eps)*max(np.max(mux),np.max(muy)))
        result["resolution_warning"]="Gaussian spectral width estimate: three angular standard deviations; fewer than 20 cells per wavelength" if shortest/max(dx,dy)<20 else "Gaussian spectral width estimate: at least 20 cells per wavelength"
    return result

def evaluate_points(model,points_m):
    m=model
    if isinstance(m,dict):
        m=validate_project({"title":"point evaluation","model":m}).model
    if m.kind=="coulomb":
        return coulomb(points_m,[q.position_m for q in m.sources],[q.charge_C for q in m.sources],
            EPS0*m.eps_r,m.exclusion_m)
    if m.kind=="ideal_plates":
        p=np.asarray(points_m,dtype=float)
        a=uniform_e(p,[m.voltage_V/m.separation_m,0,0],reference_V=m.voltage_V,eps=EPS0*m.eps_r)
        good=(p[:,0]>=0)&(p[:,0]<=m.separation_m)
        a["valid"]=good
        for key in ("phi_V","E_V_m","D_C_m2"):
            a[key][~good]=np.nan
        return a
    if m.kind=="uniform_e":
        return uniform_e(points_m,m.field_V_m,m.reference_m,m.reference_V,EPS0*m.eps_r)
    if m.kind=="wire":
        return wire(points_m,m.current_A,m.origin_m,m.axis,MU0*m.mu_r,m.exclusion_m)
    if m.kind=="loop":
        return loop(points_m,m.radius_m,m.current_A,m.origin_m,m.axis,MU0*m.mu_r,m.segments,m.exclusion_m)
    if m.kind=="uniform_b":
        return uniform_b(points_m,m.field_T,MU0*m.mu_r)
    if m.kind=="interface":
        from .validation import points
        p=points(points_m)
        x=p[:,0]
        z1=np.sqrt(MU0*m.mu_r1/(EPS0*m.eps_r1))
        z2=np.sqrt(MU0*m.mu_r2/(EPS0*m.eps_r2))
        coefficients=interface(z1,z2,m.pec)
        w=2*np.pi*m.frequency_Hz
        t=m.time_s
        k1=w*np.sqrt(EPS0*m.eps_r1*MU0*m.mu_r1)
        k2=w*np.sqrt(EPS0*m.eps_r2*MU0*m.mu_r2)
        inc=m.amplitude_V_m*np.cos(k1*x-w*t)
        ref=m.amplitude_V_m*coefficients["r"]*np.cos(-k1*x-w*t)
        tra=m.amplitude_V_m*coefficients["t"]*np.cos(k2*x-w*t)
        e=np.where(x<0,inc+ref,tra)
        h=np.where(x<0,(inc-ref)/z1,tra/z2)
        from .validation import check_output
        check_output(e,h)
        E=np.zeros_like(p)
        H=np.zeros_like(p)
        E[:,1]=e
        H[:,2]=h
        return {**coefficients,"E_V_m":E,"H_A_m":H,"valid":np.ones(len(p),bool),
            "interface_side":"x=0 uses transmitted-side limit"}
    if m.kind=="plane_wave":
        amp=np.asarray(m.polarization_real)+1j*np.asarray(m.polarization_imag)
        a=plane_wave(points_m,m.time_s,m.frequency_Hz,m.direction,amp,EPS0*m.eps_r,MU0*m.mu_r)
        if m.standing:
            # Opposite direction with identical electric phasor in lab coordinates.
            k=a["basis"][2]
            Ehat=a["Ehat"]
            Z=np.sqrt(MU0*m.mu_r/(EPS0*m.eps_r))
            phase=np.exp(2j*np.pi*m.frequency_Hz*(-np.sqrt(EPS0*m.eps_r*MU0*m.mu_r)*(np.asarray(points_m)@k)-m.time_s))
            a["E_V_m"]+=np.real(phase[:,None]*Ehat)
            a["H_A_m"]+=np.real(phase[:,None]*(-np.cross(k,Ehat)/Z))
            # Net time-averaged flux of equal counterpropagating lossless waves is zero.
            a["average_S_W_m2"]=np.zeros(3)
            for key in ("Ehat","Hhat"):
                a.pop(key)
        return a
    raise DomainError("point evaluation only available for analytic field models")

def _compute(project,cancel=None,progress=None):
    p=Project.model_validate(project)
    m=p.model
    from .requests import check_requested_fields
    check_requested_fields(p)
    project_estimate(p)
    if cancel is not None and cancel():
        return {"status":"CANCELLED","error":"cancelled before computation"}
    if isinstance(m,ScalarModel):
        return _static(m)
    if isinstance(m,(Wave1D,Wave2D)):
        return _waves(m,cancel,progress,backend="numba" if p.solver.method=="yee_numba" else "numpy")
    if m.kind=="interface":
        x=np.linspace(-m.length_m/2,m.length_m/2,m.samples)
        pts=np.zeros((len(x),3))
        pts[:,0]=x
        a=evaluate_points(m,pts)
        return {k:a[k] for k in ("r","t","R","T","interface_side")}|{"x_m":x,"E_y_V_m":a["E_V_m"][:,1],
            "H_z_A_m":a["H_A_m"][:,2],"time_s":m.time_s,
            "boundary_model":"normal incidence lossless half spaces; PEC if selected"}
    g=m.grid
    nx,ny=g.samples
    x=np.linspace(*g.x_m,nx)
    y=np.linspace(*g.y_m,ny)
    xx,yy=np.meshgrid(x,y,indexing="ij")
    pts=np.stack([xx,yy,np.full_like(xx,g.z_m)],axis=-1).reshape(-1,3)
    a=evaluate_points(m,pts)
    for k in tuple(a):
        if k not in ("basis","Ehat","Hhat","average_S_W_m2") and isinstance(a[k],
            np.ndarray) and a[k].shape[0]==len(pts):
            a[k]=a[k].reshape((nx,ny)+a[k].shape[1:])
    a.update(x_m=x,y_m=y,z_m=g.z_m,boundary_model="homogeneous analytic 3D field slice",
        realized_grid={"x_bounds_m":list(g.x_m),"y_bounds_m":list(g.y_m),"z_m":g.z_m,"samples":[nx,ny]})
    if m.kind=="ideal_plates":
        a.update(parallel_plates(m.voltage_V,m.separation_m,m.area_m2,EPS0*m.eps_r))
        a["boundary_model"]="ideal uniform gap, no fringing; outside gap masked"
    if m.kind=="plane_wave":
        a["time_s"]=m.time_s
        # The analytic polarization at the origin over one period, in the stored u/v basis.
        phases=np.linspace(0,2*np.pi,129)
        amp=np.asarray(m.polarization_real)+1j*np.asarray(m.polarization_imag)
        polarization=np.real(np.exp(-1j*phases[:,None])*amp[None,:])*(2 if m.standing else 1)
        a.update(polarization_time_s=phases/(2*np.pi*m.frequency_Hz),
                 polarization_E_u_V_m=polarization[:,0],polarization_E_v_V_m=polarization[:,1],
                 polarization_reference="analytic at origin, fixed u/v basis, one period; exp(i(k.r - omega*t))")
    if m.kind=="coulomb":
        pos=np.asarray([q.position_m for q in m.sources])
        q=np.asarray([q.charge_C for q in m.sources])
        spacing=min((g.x_m[1]-g.x_m[0])/(nx-1),(g.y_m[1]-g.y_m[0])/(ny-1))
        step=spacing*.01
        # Bounded sampled comparator; do not attach an expensive full-grid six-stencil calculation.
        indices=np.linspace(0,len(pts)-1,min(128,len(pts)),dtype=int)
        sample=pts[indices]
        estimate=potential_gradient(lambda pp:evaluate_points(m,pp),sample,step)
        exact=evaluate_points(m,sample)
        good=estimate["valid"]&exact["valid"]
        if np.any(good):
            denom=max(float(np.linalg.norm(exact["E_V_m"][good])),np.finfo(float).tiny)
            a["gradient_relative_l2"]=float(np.linalg.norm(estimate["E_V_m"][good]-exact["E_V_m"][good])/denom)
        a["gradient_comparator"]={"stencil_step_m":step,"sample_count":len(indices),
            "valid_count":int(np.sum(good)),"method":"independent centered potential differences"}
        a["external_force_N"]=external_forces(pos,q,EPS0*m.eps_r)
        a["external_force_valid"]=np.all(np.isfinite(a["external_force_N"]),axis=1)
        a["pair_energy"]=pair_energy(pos,q,EPS0*m.eps_r)
        if m.flux_sphere:
            f=m.flux_sphere
            data=flux_convergence(f.center_m,f.radius_m,pos,q,EPS0*m.eps_r,f.orders)
            a.update(flux_orders=data["orders"],flux_C=data["flux_C"],flux_abs_error_C=data["abs_error_C"],
                     flux_enclosed_charge_C=data["enclosed_charge_C"],flux_quadrature=data["quadrature"])
        if len(q)==2 and q[0]==-q[1] and q[0]!=0:
            center=pos.mean(axis=0)
            moment=q[0]*(pos[0]-pos[1])
            approx=dipole_far(pts,moment,center,EPS0*m.eps_r,m.exclusion_m)
            a["dipole_far_phi_V"]=approx["phi_V"].reshape(nx,ny)
            a["dipole_far_E_V_m"]=approx["E_V_m"].reshape(nx,ny,3)
            separation=np.hypot.reduce(pos[0]-pos[1])
            if separation>0:
                direction=(pos[0]-pos[1])/separation
                distance=separation*np.array([4.,8.,16.,32.])+2*m.exclusion_m
                samples=center+distance[:,None]*direction
                exact=evaluate_points(m,samples)
                far=dipole_far(samples,moment,center,EPS0*m.eps_r,m.exclusion_m)
                valid=exact["valid"]&far["valid"]
                e_exact=np.hypot.reduce(exact["E_V_m"][valid],axis=1)
                nonzero=e_exact>0
                if np.any(nonzero):
                    a["dipole_far_distance_m"]=distance[valid][nonzero]
                    a["dipole_far_relative_error"]=np.hypot.reduce(exact["E_V_m"][valid]-far["E_V_m"][valid],
                        axis=1)[nonzero]/e_exact[nonzero]
            a["dipole_far_valid"]=approx["valid"].reshape(nx,ny)
            a["dipole_far_model"]="far-field approximation; compare only when distance greatly exceeds source separation"
    if getattr(m,"field_lines",None):
        f=m.field_lines
        bundle=fieldline_bundle(lambda pts:evaluate_points(m,pts),f.seeds_m,f.bounds_m,f.step_m,f.steps,
            f.min_field,exclusion_spheres=(pos,np.full(len(pos),
            m.exclusion_m)) if m.kind=="coulomb" else None)
        a.update(fieldline_vertices_m=bundle["vertices_m"],fieldline_offsets=bundle["offsets"],
            fieldline_stop_reasons=bundle["stop_reasons"],fieldline_method=bundle["method"])
    if m.kind=="loop":
        z=np.linspace(-2*m.radius_m,2*m.radius_m,81)
        axis=unit(m.axis,"axis")
        pz=np.asarray(m.origin_m)+z[:,None]*axis
        numeric=loop(pz,m.radius_m,m.current_A,m.origin_m,m.axis,MU0*m.mu_r,m.segments,m.exclusion_m)
        orders=np.array([32,64,128,256])
        exact=loop_axis(z,m.radius_m,m.current_A,MU0*m.mu_r)
        errors=[]
        for n in orders:
            b=loop(pz,m.radius_m,m.current_A,m.origin_m,m.axis,MU0*m.mu_r,int(n),0)["B_T"]@axis
            errors.append(float(np.linalg.norm(b-exact)/max(np.linalg.norm(exact),np.finfo(float).tiny)))
        a["loop_refinement_segments"]=orders
        a["loop_refinement_relative_l2"]=np.array(errors)
        moment=m.current_A*np.pi*m.radius_m**2*axis
        far_r=m.radius_m*np.array([4.,8.,16.,32.])
        far_points=np.asarray(m.origin_m)+far_r[:,None]*axis
        far=magnetic_dipole_far(far_points,moment,m.origin_m,MU0*m.mu_r)["B_T"]@axis
        truth=loop_axis(far_r,m.radius_m,m.current_A,MU0*m.mu_r)
        a["loop_far_distance_m"]=far_r
        a["loop_far_relative_error"]=abs(far-truth)/np.maximum(abs(truth),np.finfo(float).tiny)
        a.update(loop_axis_z_m=z,loop_axis_numeric_T=numeric["B_T"]@axis,
            loop_axis_numeric_valid=numeric["valid"],
                 loop_axis_exact_T=loop_axis(z,m.radius_m,m.current_A,MU0*m.mu_r))
    if m.kind=="wire":
        a["ampere_circulation_A"]=ampere_circle(m.current_A,1.,MU0*m.mu_r)
    return a

# All entries route to existing implemented kernels; the public registry is immutable.
from types import MappingProxyType
METHODS=MappingProxyType({
    "coulomb":"analytic","uniform_e":"analytic","ideal_plates":"analytic","wire":"analytic","loop":"analytic",
    "uniform_b":"analytic","plane_wave":"analytic","interface":"analytic",
    "electrostatic_fv2d":"fv_direct","magnetostatic_az2d":"fv_direct",
    "yee1d":"yee_reference","tmz2d":"yee_reference",
})
def compute(project,cancel=None,progress=None):
    p=Project.model_validate(project)
    if p.model.kind not in METHODS:
        raise DomainError("unsupported model")
    allowed=("auto",METHODS[p.model.kind],"yee_numba") if p.model.kind in ("yee1d","tmz2d") else ("auto",METHODS[p.model.kind])
    if p.solver.method not in allowed:
        raise DomainError("incompatible solver")
    result=_compute(p,cancel=cancel,progress=progress)
    if result.get("status","OK")=="OK":
        from .requests import check_output_requests
        check_output_requests(p,result)
    return result
