"""Native scientific diagnostics; never infer scientific values from rendered pixels.

All physical collocations below are explicitly approximations. FV circulation
is an oriented integral over the original discrete faces, not a reconstruction.
"""
from dataclasses import dataclass
import numpy as np
from .validation import DomainError, scalar, integer, finite, check_output
from .analytic import sphere_flux, fieldline, coulomb
from .constants import EPS0

def flux_convergence(center_m, radius_m, positions_m, charges_C, eps=EPS0, orders=(8,16,32,64)):
    center=finite(center_m,"center");positions=finite(positions_m,"positions")
    radius=scalar(radius_m,"radius",positive=True)
    q=finite(charges_C,"charge")
    if center.shape!=(3,) or positions.ndim!=2 or positions.shape[1]!=3 or q.shape!=(len(positions),):
        raise DomainError("flux geometry")
    radii=np.hypot.reduce(positions-center,axis=1)
    if np.any(np.isclose(radii,radius,rtol=1e-13,atol=0)):raise DomainError("charge on flux surface")
    exact=float(np.sum(q[radii<radius]))
    if not 1<=len(orders)<=8:raise DomainError("quadrature order count")
    n=np.array([integer(i,"order",4,256) for i in orders])
    if np.any(np.diff(n)<=0):raise DomainError("quadrature orders must increase")
    flux=np.array([sphere_flux(center,radius,positions,q,eps,int(i)) for i in n])
    check_output(flux)
    return {"orders":n,"flux_C":flux,"enclosed_charge_C":exact,"abs_error_C":abs(flux-exact),
            "quadrature":"Gauss-Legendre cos(theta), periodic azimuth, outward D normal"}

def fieldline_bundle(evaluate,seeds_m,bounds_m,step_m,steps=1000,min_field=0.,exclusion_spheres=None):
    seeds=finite(seeds_m,"seeds")
    if seeds.ndim!=2 or seeds.shape[1]!=3 or len(seeds)>128:raise DomainError("expected at most 128 three-component seeds")
    steps=integer(steps,"steps",1,10000)
    if steps*len(seeds)>100000:raise DomainError("field-line sample budget")
    paths=[];offsets=[0];reasons=[]
    for seed in seeds:
        path,reason=fieldline(evaluate,seed,bounds_m,step_m,steps,min_field,exclusion_spheres)
        path=np.asarray(path,dtype=float).reshape(-1,3)
        paths.append(path);offsets.append(offsets[-1]+len(path));reasons.append(reason)
    return {"vertices_m":np.concatenate(paths) if paths else np.empty((0,3)),
            "offsets":np.array(offsets,dtype=np.int64),"stop_reasons":reasons,
            "method":"normalized field RK2, bounded step; geometry, not particle motion or flux"}

def pair_energy(positions_m, charges_C, eps=EPS0):
    p=finite(positions_m,"positions");q=finite(charges_C,"charges")
    eps=scalar(eps,"eps",positive=True)
    if p.ndim!=2 or p.shape[1]!=3 or q.shape!=(len(p),):raise DomainError("charge geometry")
    energy=0.
    for i in range(len(q)):
        r=np.hypot.reduce(p[i+1:]-p[i],axis=1)
        if np.any(r==0):return {"potential_energy_J":None,"status":"SINGULAR"}
        with np.errstate(over="raise",divide="raise",invalid="raise"):
            energy+=float(np.sum(q[i]*q[i+1:]/(4*np.pi*eps*r)))
    check_output(np.asarray(energy))
    return {"potential_energy_J":energy,"status":"OK","convention":"unique pairs, no self-energy"}

def fv_circulation(result, box=None):
    """CCW line integral of H on rectangular FV cell faces, independently summed."""
    hx=np.asarray(result["H_x_A_m"]);hy=np.asarray(result["H_y_A_m"])
    nx,ny=hx.shape[0],hy.shape[1]
    if hx.shape!=(nx,ny+1) or hy.shape!=(nx+1,ny):raise DomainError("native H face shapes")
    dx=scalar(result["dx_m"],"dx",positive=True);dy=scalar(result["dy_m"],"dy",positive=True)
    if box is None:box=(0,0,nx,ny)
    if len(box)!=4:raise DomainError("four cell boundary indices required")
    i,j,I,J=[integer(v,"index",0,n) for v,n in zip(box,(nx,ny,nx,ny))]
    if i>=I or j>=J:raise DomainError("empty circulation rectangle")
    circulation=float(dx*np.sum(hx[i:I,j]-hx[i:I,J])+dy*np.sum(hy[I,j:J]-hy[i,j:J]))
    source=finite(result["source_density"],"J_z")
    if source.shape!=(nx,ny):raise DomainError("source map shape")
    current=float(dx*dy*np.sum(source[i:I,j:J]))
    return {"circulation_A":circulation,"enclosed_current_A":current,"balance_A":circulation-current,
            "box_indices":[i,j,I,J],"orientation":"counterclockwise viewed from +z",
            "method":"native FV tangential H faces, piecewise constant along each face"}

def _center_edges(a,axis,periodic=False):
    if periodic:return .5*(a+np.roll(a,1,axis=axis))
    a=np.moveaxis(a,axis,0)
    return np.moveaxis(np.concatenate([a[:1],.5*(a[:-1]+a[1:]),a[-1:]],axis=0),0,axis)

def physical_wave_snapshot(run,index):
    """Approximate instantaneous physical E,H,u,S at recorded E time.

    H is first averaged between its two adjacent half times using the
    production magnetic update, then averaged between adjacent spatial
    samples (one-sided at PEC walls). Native fields are untouched.
    """
    from .workspace import Run,load_run
    run=run if isinstance(run,Run) else load_run(run)
    a=run.arrays;d=run.manifest["diagnostics"]
    index=integer(index,"native index",0,len(a.get("time_E_s",[]))-1)
    dt=d["dt_s"];ep=a["eps_F_m"]
    if "E_y_V_m" in a:
        e=a["E_y_V_m"][index];hm=a["H_z_A_m"][index];mu=a["mu_H_m"]
        dx=float(a["x_H_m"][1]-a["x_H_m"][0])
        periodic=d["boundary"]=="periodic"
        derivative=(np.roll(e,-1)-e)/dx if periodic else np.diff(e)/dx
        hp=hm-dt/mu*derivative
        h=_center_edges(.5*(hm+hp),0,periodic)
        # Interpolate B and H independently, not mu times interpolated H.
        b=_center_edges(mu*.5*(hm+hp),0,periodic)
        return {"E_y_V_m":e.copy(),"H_z_A_m":h,"B_z_T":b,"energy_density_J_m3":.5*(ep*e*e+_center_edges(mu*(.5*(hm+hp))**2,0,periodic)),
                "S_x_W_m2":e*h,"x_m":a["x_E_m"].copy(),"time_s":float(a["time_E_s"][index]),
                "method":"approximate time and spatial collocation; native quadratic magnetic energy averaged; PEC one-sided H"}
    if "E_z_V_m" in a:
        e=a["E_z_V_m"][index];hx=a["H_x_A_m"][index];hy=a["H_y_A_m"][index]
        mx=a["mu_x_H_m"];my=a["mu_y_H_m"]
        dx=float(a["x_E_m"][1]-a["x_E_m"][0]);dy=float(a["y_E_m"][1]-a["y_E_m"][0])
        px=hx-dt/mx*np.diff(e,axis=1)/dy;py=hy+dt/my*np.diff(e,axis=0)/dx
        hx0=.5*(hx+px);hy0=.5*(hy+py)
        hxc=_center_edges(hx0,1);hyc=_center_edges(hy0,0)
        bx=_center_edges(mx*hx0,1);by=_center_edges(my*hy0,0)
        return {"E_z_V_m":e.copy(),"H_x_A_m":hxc,"H_y_A_m":hyc,"B_x_T":bx,"B_y_T":by,
                "energy_density_J_m3":.5*(ep*e*e+_center_edges(mx*hx0**2,1)+_center_edges(my*hy0**2,0)),"S_x_W_m2":-e*hyc,"S_y_W_m2":e*hxc,
                "x_m":a["x_E_m"].copy(),"y_m":a["y_E_m"].copy(),"time_s":float(a["time_E_s"][index]),
                "method":"approximate time and spatial collocation; PEC one-sided H"}
    raise DomainError("physical wave snapshot requires a native Yee run")

def separated_pulse_interface(intervals=2400):
    """Independent separated-pulse energy experiment in a periodic finite box.

    Dimensionless eps1=mu1=mu2=1, eps2=4, c1=1, length=12.
    The second periodic interface is never reached by the main pulse.
    E is a Gaussian, H is initialized at its native half time using the
    continuum traveling pulse, so errors include the initialization dispersion.
    """
    from .yee import yee1d
    n=integer(intervals,"intervals",600,9600)
    if n%2:raise DomainError("even intervals required")
    L=12.;dx=L/n;dt=.6*dx;steps=round(4.8/dt)
    x=np.arange(n)*dx;xh=x+dx/2
    eps=np.where(x<6,1.,4.)
    e=np.exp(-.5*((x-3)/.25)**2)
    hm=np.exp(-.5*((xh-3+dt/2)/.25)**2)
    result=yee1d(L,n,steps,stride=steps,eps=eps,mu=1.,dt=dt,E0=e,Hminus=hm)
    E=result["E_y_V_m"][-1];H=result["H_z_A_m"][-1]
    Hp=H-dt/dx*(np.roll(E,-1)-E)
    u_e=.5*dx*eps*E**2;u_h=.5*dx*H*Hp
    inc=result["modified_energy_J_m2"][0]
    reflected=float((np.sum(u_e[x<6])+np.sum(u_h[xh<6]))/inc)
    transmitted=float((np.sum(u_e[x>=6])+np.sum(u_h[xh>=6]))/inc)
    # A guard band ensures the integrated separated fields are not overlapping
    # at the interface, and the distant periodic seam remains unexcited.
    interface=(abs(x-6)<.2)|(x<.2)|(x>11.8)
    interface_fraction=float(np.sum(abs(u_e[interface]))/inc)
    return {"intervals":n,"dx":dx,"dt":dt,"steps":steps,"R":reflected,"T":transmitted,
            "R_exact":1/9,"T_exact":8/9,"balance":reflected+transmitted-1,
            "interface_electric_energy_fraction":interface_fraction,
            "model":"dimensionless separated Gaussian; periodic seam not reached; native modified energy split by half-space"}
