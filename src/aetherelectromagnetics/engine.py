"""Dispatch typed experiments to the actual numerical kernels."""
import numpy as np
from .models import Project,ScalarModel,Wave1D,Wave2D,aligned,validate_project
from .constants import EPS0,MU0
from .analytic import coulomb,uniform_e,wire,loop,uniform_b,plane_wave,interface
from .fv import electrostatic,magnetostatic
from .yee import yee1d,tmz2d
from .validation import DomainError

def _static(m):
    nx,ny=m.domain.cells
    material={a.id:a for a in m.materials}
    electric=m.kind=="electrostatic_fv2d"
    def coefficient(mat):return EPS0*mat.eps_r if electric else MU0*mat.mu_r
    k=np.full((nx,ny),coefficient(material[m.background_material]))
    for r in m.regions:
        i,j,I,J=aligned(r.bounds_m,m.domain);k[i:I,j:J]=coefficient(material[r.material_id])
    density=np.zeros_like(k)
    for s in m.sources:
        if s.kind=="uniform":density+=s.value
        elif s.kind=="rectangle":
            i,j,I,J=aligned(s.bounds_m,m.domain);density[i:I,j:J]+=s.value
        else:
            x=(np.arange(nx)+.5)/nx;y=(np.arange(ny)+.5)/ny
            density+=s.value*np.sin(np.pi*x[:,None])*np.sin(np.pi*y[None,:])
    bc={}
    for side,b in m.boundaries.items():
        d=b.model_dump();key=next(k for k in d if k.startswith("value_"))
        bc[side]={"kind":"dirichlet" if b.kind in ("potential","vector_potential") else "neumann","value":d[key],"label":b.label or side}
    fn=electrostatic if electric else magnetostatic
    a=fn(m.domain.length_m,m.domain.cells,k,density,bc,gauge=m.gauge,origin_m=m.domain.origin_m)
    if electric:
        keys=["phi_V","D_x_C_m2","D_y_C_m2","E_x_V_m","E_y_V_m","capacitance_F_m","energy_J_m"]
        a["electrode_charge_C_m"]=a["electrode_charge"]
        a["boundary_outward_C_m"]=a["boundary_outward"]
    else:
        keys=["A_z_T_m","H_x_A_m","H_y_A_m","B_x_T","B_y_T","B_x_compatible_T","B_y_compatible_T","div_B_T_m","energy_J_m"]
        a["boundary_outward_A"]=a["boundary_outward"]
    result={k:a[k] for k in keys+["x_m","y_m","normalized_residual","residual","global_balance","dx_m","dy_m"]}
    result["material_coefficient"]=k;result["source_density"]=density
    result.update({k:v for k,v in a.items() if k.startswith(("electrode_charge_C","boundary_outward_"))})
    result["boundary_model"]="closed rectangular scalar finite volume; invariant z; center gradients reconstructed"
    return result

def _pulse(source,shape):
    if source is None:return None
    def current(t):
        result=np.zeros(shape)
        result[source.index]=source.amplitude_A_m2*np.exp(-.5*((t-source.center_s)/source.width_s)**2)
        return result
    return current

def _waves(m,cancel,progress):
    mat=m.material
    common=dict(steps=m.steps,stride=m.stride,dt=m.dt_s,safety=m.safety,mode=m.mode,cancel=cancel,progress=progress)
    if isinstance(m,Wave1D):
        shape=(m.intervals+(m.boundary=="pec"),)
        return yee1d(m.length_m,m.intervals,boundary=m.boundary,eps=EPS0*mat.eps_r,mu=MU0*mat.mu_r,
                     sigma=mat.sigma_S_m,E0=m.initial_E_V_m,current=_pulse(m.current,shape),**common)
    nx,ny=m.intervals;dx,dy=np.array(m.length_m)/m.intervals
    materials={a.id:a for a in (mat,*m.materials)}
    def sampled(xs,ys,attr,scale):
        a=np.full((len(xs),len(ys)),getattr(mat,attr)*scale)
        for r in m.regions:
            x,y,X,Y=r.bounds_m
            # Half-open internal regions; include outer upper boundary if coincident.
            mask=((xs>=x)&((xs<X)|((X==m.length_m[0])&(xs<=X))))[:,None]&((ys>=y)&((ys<Y)|((Y==m.length_m[1])&(ys<=Y))))[None,:]
            a[mask]=getattr(materials[r.material_id],attr)*scale
        return a
    x=np.arange(nx+1)*dx;y=np.arange(ny+1)*dy
    eps=sampled(x,y,"eps_r",EPS0);sigma=sampled(x,y,"sigma_S_m",1.)
    mux=sampled(x,y[:-1]+dy/2,"mu_r",MU0);muy=sampled(x[:-1]+dx/2,y,"mu_r",MU0)
    result=tmz2d(m.length_m,m.intervals,eps=eps,mu_x=mux,mu_y=muy,sigma=sigma,current=_pulse(m.current,(nx+1,ny+1)),**common)
    result["eps_F_m"]=eps;result["sigma_S_m"]=sigma;result["mu_x_H_m"]=mux;result["mu_y_H_m"]=muy
    return result

def evaluate_points(model,points_m):
    m=model
    if isinstance(m,dict):
        m=validate_project({"title":"point evaluation","model":m}).model
    if m.kind=="coulomb":return coulomb(points_m,[q.position_m for q in m.sources],[q.charge_C for q in m.sources],EPS0*m.eps_r,m.exclusion_m)
    if m.kind=="uniform_e":return uniform_e(points_m,m.field_V_m,m.reference_m,m.reference_V,EPS0*m.eps_r)
    if m.kind=="wire":return wire(points_m,m.current_A,m.origin_m,m.axis,MU0*m.mu_r,m.exclusion_m)
    if m.kind=="loop":return loop(points_m,m.radius_m,m.current_A,m.origin_m,m.axis,MU0*m.mu_r,m.segments,m.exclusion_m)
    if m.kind=="uniform_b":return uniform_b(points_m,m.field_T,MU0*m.mu_r)
    if m.kind=="plane_wave":
        amp=np.asarray(m.polarization_real)+1j*np.asarray(m.polarization_imag)
        a=plane_wave(points_m,m.time_s,m.frequency_Hz,m.direction,amp,EPS0*m.eps_r,MU0*m.mu_r)
        if m.standing:
            # Opposite direction with identical electric phasor in lab coordinates.
            k=a["basis"][2];Ehat=a["Ehat"];Z=np.sqrt(MU0*m.mu_r/(EPS0*m.eps_r))
            phase=np.exp(2j*np.pi*m.frequency_Hz*(-np.sqrt(EPS0*m.eps_r*MU0*m.mu_r)*(np.asarray(points_m)@k)-m.time_s))
            a["E_V_m"]+=np.real(phase[:,None]*Ehat)
            a["H_A_m"]+=np.real(phase[:,None]*(-np.cross(k,Ehat)/Z))
            for key in ("Ehat","Hhat","average_S_W_m2"):a.pop(key)
        return a
    raise DomainError("point evaluation only available for analytic field models")

def compute(project,cancel=None,progress=None):
    p=Project.model_validate(project);m=p.model
    if isinstance(m,ScalarModel):return _static(m)
    if isinstance(m,(Wave1D,Wave2D)):return _waves(m,cancel,progress)
    if m.kind=="interface":
        z1=np.sqrt(MU0*m.mu_r1/(EPS0*m.eps_r1));z2=np.sqrt(MU0*m.mu_r2/(EPS0*m.eps_r2))
        a=interface(z1,z2,m.pec)
        x=np.linspace(-m.length_m/2,m.length_m/2,m.samples)
        w=2*np.pi*m.frequency_Hz;t=m.time_s
        k1=w*np.sqrt(EPS0*m.eps_r1*MU0*m.mu_r1);k2=w*np.sqrt(EPS0*m.eps_r2*MU0*m.mu_r2)
        inc=m.amplitude_V_m*np.cos(k1*x-w*t)
        ref=m.amplitude_V_m*a["r"]*np.cos(-k1*x-w*t)
        tra=m.amplitude_V_m*a["t"]*np.cos(k2*x-w*t)
        return {**a,"x_m":x,"E_y_V_m":np.where(x<0,inc+ref,tra),"H_z_A_m":np.where(x<0,(inc-ref)/z1,tra/z2),"time_s":t,"boundary_model":"normal incidence lossless half spaces; PEC if selected"}
    g=m.grid;nx,ny=g.samples
    x=np.linspace(*g.x_m,nx);y=np.linspace(*g.y_m,ny)
    xx,yy=np.meshgrid(x,y,indexing="ij")
    pts=np.stack([xx,yy,np.full_like(xx,g.z_m)],axis=-1).reshape(-1,3)
    a=evaluate_points(m,pts)
    for k in tuple(a):
        if k not in ("basis","Ehat","Hhat","average_S_W_m2") and isinstance(a[k],np.ndarray) and a[k].shape[0]==len(pts):
            a[k]=a[k].reshape((nx,ny)+a[k].shape[1:])
    a.update(x_m=x,y_m=y,z_m=g.z_m,boundary_model="homogeneous analytic 3D field slice")
    return a
