"""Homogeneous linear SI fields; singular samples are masked, not regularized."""
import numpy as np
from .constants import EPS0, MU0
from .validation import (DomainError, finite, scalar, vector, unit, points, integer,
                         check_output)

def coulomb(points_m, positions_m, charges_C, eps=EPS0, exclusion_m=0.0, block=2048):
    p, qpos = points(points_m), points(positions_m)
    q = finite(charges_C, "charges_C")
    eps = scalar(eps, "eps", positive=True)
    mask_r = scalar(exclusion_m, "exclusion_m", nonnegative=True)
    block = integer(block, "block", 1, 8192)
    if q.shape != (len(qpos),) or len(qpos) > 4096:
        raise DomainError("charge count mismatch or limit")
    phi = np.zeros(len(p))
    E = np.zeros_like(p)
    valid = np.ones(len(p), dtype=bool)
    # Bound temporary matrix by source count as well as requested block.
    block = min(block, max(1, 262144 // max(1, len(q))))
    for start in range(0, len(p), block):
        s = slice(start, start+block)
        d = p[s,None,:] - qpos[None,:,:]
        rad = np.hypot.reduce(d, axis=2)
        check_output(d,rad)
        good = np.all(rad > mask_r, axis=1)
        valid[s] = good
        rr = rad[good]
        dd = d[good]
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            w = q[None,:] / (4*np.pi*eps*rr)
            phi[s][good] = np.sum(w, axis=1)
            E[s][good] = np.sum((w/rr/rr)[:,:,None]*dd, axis=1)
    check_output(phi[valid], E[valid], eps*E[valid])
    phi[~valid] = np.nan
    E[~valid] = np.nan
    return {"phi_V":phi, "E_V_m":E, "D_C_m2":eps*E, "valid":valid}

def uniform_e(points_m, field_V_m, reference_m=(0,0,0), reference_V=0.0, eps=EPS0):
    p = points(points_m); e = vector(field_V_m,"E")
    eps=scalar(eps,"eps",positive=True)
    phi = scalar(reference_V,"phi")-(p-vector(reference_m,"reference"))@e
    E=np.broadcast_to(e,p.shape).copy()
    check_output(phi,E,eps*E)
    return {"phi_V":phi,"E_V_m":E,"D_C_m2":eps*E,"valid":np.ones(len(p),bool)}

def dipole_far(points_m, moment_C_m, origin_m=(0,0,0), eps=EPS0, exclusion_m=0):
    p=points(points_m)-vector(origin_m,"origin")
    m=vector(moment_C_m,"moment")
    eps=scalar(eps,"eps",positive=True)
    rad=np.hypot.reduce(p,axis=1)
    check_output(p,rad)
    valid=rad>scalar(exclusion_m,"exclusion",nonnegative=True)
    phi=np.full(len(p),np.nan); E=np.full_like(p,np.nan)
    r=rad[valid]; u=p[valid]/r[:,None]; dot=u@m
    phi[valid]=dot/(4*np.pi*eps*r**2)
    E[valid]=(3*dot[:,None]*u-m)/(4*np.pi*eps*r[:,None]**3)
    check_output(phi[valid],E[valid])
    return {"phi_V":phi,"E_V_m":E,"valid":valid}

def external_forces(positions_m, charges_C, eps=EPS0):
    p=points(positions_m); q=finite(charges_C,"q")
    if q.shape!=(len(p),): raise DomainError("charge shape")
    result=[]
    for i in range(len(p)):
        keep=np.arange(len(p))!=i
        f=coulomb(p[i:i+1],p[keep],q[keep],eps)
        with np.errstate(over="raise",invalid="ignore"):
            value=q[i]*f["E_V_m"][0]
        if f["valid"][0]:check_output(value)
        result.append(value)
    return np.asarray(result,dtype=float).reshape(-1,3)

def sphere_flux(center_m, radius_m, positions_m, charges_C, eps=EPS0, order=64):
    center=vector(center_m,"center"); radius=scalar(radius_m,"radius",positive=True)
    n=integer(order,"order",4,256)
    pos=points(positions_m)
    if np.any(np.isclose(np.linalg.norm(pos-center,axis=1),radius,rtol=1e-13,atol=0)):
        raise DomainError("charge on integration surface")
    z,w=np.polynomial.legendre.leggauss(n)
    az=np.arange(2*n)*np.pi/n
    rr=np.sqrt(1-z*z)
    u=np.stack(np.broadcast_arrays(rr[:,None]*np.cos(az),rr[:,None]*np.sin(az),z[:,None]),axis=-1)
    d=coulomb(center+radius*u.reshape(-1,3),pos,charges_C,eps)["D_C_m2"].reshape(u.shape)
    return float(radius**2*np.pi/n*np.sum(w[:,None]*np.sum(d*u,axis=2)))

def fieldline(evaluate, seed_m, bounds_m, step_m, steps=1000, min_field=0.0, exclusion_spheres=None):
    x=vector(seed_m,"seed"); bounds=finite(bounds_m,"bounds")
    h=scalar(step_m,"step",positive=True); floor=scalar(min_field,"min_field",nonnegative=True)
    n=integer(steps,"steps",1,10000)
    if bounds.shape!=(2,3) or np.any(bounds[0]>=bounds[1]):
        raise DomainError("bounds must be lower/upper vectors")
    path=[]
    centers,radii=(None,None) if exclusion_spheres is None else exclusion_spheres
    if centers is not None:
        centers=points(centers);radii=finite(radii,"exclusion radii")
        if radii.shape!=(len(centers),) or np.any(radii<0):raise DomainError("invalid exclusion spheres")
    def crosses(a,b):
        if centers is None:return False
        direction=b-a;length2=float(direction@direction)
        if length2==0:return False
        t=np.clip((centers-a)@direction/length2,0,1)
        dist=np.hypot.reduce(centers-a-t[:,None]*direction,axis=1)
        return bool(np.any(dist<=radii))
    for _ in range(n):
        if np.any(x<bounds[0]) or np.any(x>bounds[1]): return np.array(path),"boundary"
        a=evaluate(x[None,:])
        if not a["valid"][0]: return np.array(path),"mask"
        path.append(x.copy())
        v=a["E_V_m"][0]; norm=np.hypot.reduce(v)
        check_output(v,np.asarray(norm))
        if norm<=floor: return np.array(path),"low_field"
        mid=x+0.5*h*v/norm
        if np.any(mid<bounds[0]) or np.any(mid>bounds[1]): return np.array(path),"boundary"
        if crosses(x,mid):return np.array(path),"mask"
        a=evaluate(mid[None,:])
        if not a["valid"][0]: return np.array(path),"mask"
        v=a["E_V_m"][0]; norm=np.hypot.reduce(v)
        check_output(v,np.asarray(norm))
        if norm<=floor: return np.array(path),"low_field"
        nxt=x+h*v/norm
        if np.any(nxt<bounds[0]) or np.any(nxt>bounds[1]):return np.array(path),"boundary"
        if crosses(x,nxt):return np.array(path),"mask"
        if not evaluate(nxt[None,:])["valid"][0]:return np.array(path),"mask"
        x=nxt
    return np.array(path),"budget"

def wire(points_m, current_A, origin_m=(0,0,0), axis=(0,0,1), mu=MU0, exclusion_m=0):
    p=points(points_m)-vector(origin_m,"origin")
    axis=unit(axis,"axis"); I=scalar(current_A,"I"); mu=scalar(mu,"mu",positive=True)
    d=p-(p@axis)[:,None]*axis
    r=np.hypot.reduce(d,axis=1)
    check_output(d,r)
    valid=r>scalar(exclusion_m,"exclusion",nonnegative=True)
    B=np.full_like(d,np.nan)
    B[valid]=mu*I/(2*np.pi)*np.cross(axis,d[valid])/r[valid,None]**2
    check_output(B[valid], B[valid]/mu)
    return {"B_T":B,"H_A_m":B/mu,"valid":valid}

def uniform_b(points_m, field_T, mu=MU0):
    p=points(points_m); mu=scalar(mu,"mu",positive=True)
    B=np.broadcast_to(vector(field_T,"B"),p.shape).copy()
    check_output(B,B/mu)
    return {"B_T":B,"H_A_m":B/mu,"valid":np.ones(len(p),bool)}

def magnetic_force(charge_C, velocity_m_s, field_T):
    force=scalar(charge_C,"q")*np.cross(vector(velocity_m_s,"v"),vector(field_T,"B"))
    check_output(force)
    return force

def loop(points_m, radius_m, current_A, origin_m=(0,0,0), axis=(0,0,1), mu=MU0, segments=128, exclusion_m=0):
    p=points(points_m)-vector(origin_m,"origin")
    a=scalar(radius_m,"radius",positive=True); I=scalar(current_A,"I")
    mu=scalar(mu,"mu",positive=True); n=integer(segments,"segments",8,4096)
    normal=unit(axis,"axis")
    ref=np.eye(3)[np.argmin(abs(normal))]
    u=unit(np.cross(ref,normal),"u"); v=np.cross(normal,u)
    theta=np.arange(n+1)*2*np.pi/n
    vertices=a*(np.cos(theta)[:,None]*u+np.sin(theta)[:,None]*v)
    dl=np.diff(vertices,axis=0); mid=(vertices[1:]+vertices[:-1])/2
    z=p@normal; radial=np.linalg.norm(p-z[:,None]*normal,axis=1)
    exclusion_m=scalar(exclusion_m,"exclusion",nonnegative=True)
    valid=np.hypot(radial-a,z)>max(exclusion_m,8*np.finfo(float).eps*a)
    B=np.full_like(p,np.nan)
    block=max(1,131072//n)
    for i in range(0,len(p),block):
        s=slice(i,i+block); d=p[s,None,:]-mid
        dist=np.linalg.norm(d,axis=2)
        # Reject the actual polygon filament as well as the ideal circle.
        rel=p[s,None,:]-vertices[:-1]
        t=np.clip(np.sum(rel*dl,axis=2)/np.sum(dl*dl,axis=1),0,1)
        edge=np.linalg.norm(rel-t[:,:,None]*dl,axis=2)
        ok=valid[s]&np.all(edge>max(exclusion_m,8*np.finfo(float).eps*a),axis=1)&np.all(dist>0,axis=1)
        valid[s]=ok
        B[s][ok]=mu*I/(4*np.pi)*np.sum(np.cross(dl,d[ok])/dist[ok,:,None]**3,axis=1)
    check_output(B[valid],B[valid]/mu)
    return {"B_T":B,"H_A_m":B/mu,"valid":valid}

def loop_axis(z_m, radius_m, current_A, mu=MU0):
    z=finite(z_m,"z"); a=scalar(radius_m,"a",positive=True)
    return scalar(mu,"mu",positive=True)*scalar(current_A,"I")*a*a/(2*(a*a+z*z)**1.5)

def interface(Z1,Z2=None,pec=False):
    z1=scalar(Z1,"Z1",positive=True)
    if pec: return {"r":-1.0,"t":0.0,"R":1.0,"T":0.0}
    z2=scalar(Z2,"Z2",positive=True)
    scale=max(z1,z2); a,b=z1/scale,z2/scale
    r=(b-a)/(a+b); t=2*b/(a+b)
    return {"r":r,"t":t,"R":r*r,"T":4*a*b/(a+b)**2}

def plane_wave(points_m,time_s,frequency_Hz,direction=(0,0,1),polarization=(1,0),eps=EPS0,mu=MU0):
    p=points(points_m); t=scalar(time_s,"time"); f=scalar(frequency_Hz,"frequency",positive=True)
    eps=scalar(eps,"eps",positive=True); mu=scalar(mu,"mu",positive=True)
    k=unit(direction,"direction"); ref=np.eye(3)[np.argmin(abs(k))]
    u=unit(ref-(ref@k)*k,"u"); v=np.cross(k,u)
    amp=np.asarray(polarization,dtype=np.complex128)
    if amp.shape!=(2,) or not np.all(np.isfinite(amp)): raise DomainError("polarization")
    Ehat=amp[0]*u+amp[1]*v; Z=np.sqrt(mu/eps); Hhat=np.cross(k,Ehat)/Z
    phase=np.exp(2j*np.pi*f*(np.sqrt(eps*mu)*(p@k)-t))
    E=np.real(phase[:,None]*Ehat); H=np.real(phase[:,None]*Hhat)
    check_output(E,H)
    check_output(Ehat,Hhat,np.real(np.cross(Ehat,Hhat.conj())))
    return {"E_V_m":E,"H_A_m":H,"Ehat":Ehat,"Hhat":Hhat,
            "average_S_W_m2":0.5*np.real(np.cross(Ehat,Hhat.conj())),
            "basis":np.stack((u,v,k)),"valid":np.ones(len(p),bool)}

def parallel_plates(voltage_V,separation_m,area_m2,eps=EPS0):
    """Ideal uniform parallel plates; neglect fringing. Total quantities require explicit area."""
    V=scalar(voltage_V,"voltage");d=scalar(separation_m,"separation",positive=True)
    A=scalar(area_m2,"area",positive=True);eps=scalar(eps,"eps",positive=True)
    C=eps*A/d;E=V/d;U=.5*C*V*V
    check_output(np.asarray([C,E,U]))
    return {"E_normal_V_m":E,"capacitance_F":C,"energy_J":U,"charge_C":C*V,
            "approximation":"ideal parallel plates; no fringing"}

def magnetic_dipole_far(points_m,moment_A_m2,origin_m=(0,0,0),mu=MU0,exclusion_m=0):
    p=points(points_m)-vector(origin_m,"origin");m=vector(moment_A_m2,"moment")
    mu=scalar(mu,"mu",positive=True);r=np.hypot.reduce(p,axis=1)
    valid=r>scalar(exclusion_m,"exclusion",nonnegative=True)
    B=np.full_like(p,np.nan);u=p[valid]/r[valid,None]
    B[valid]=mu*(3*(u@m)[:,None]*u-m)/(4*np.pi*r[valid,None]**3)
    check_output(B[valid],B[valid]/mu)
    return {"B_T":B,"H_A_m":B/mu,"valid":valid}

def potential_gradient(evaluate,points_m,step_m):
    """Independent centered comparator; masks a point when either stencil endpoint is invalid."""
    p=points(points_m);h=scalar(step_m,"step",positive=True)
    grad=np.full_like(p,np.nan);valid=np.ones(len(p),bool)
    for i,axis in enumerate(np.eye(3)):
        a=evaluate(p+h*axis);b=evaluate(p-h*axis)
        ok=a["valid"]&b["valid"];valid&=ok
        grad[ok,i]=-(a["phi_V"][ok]-b["phi_V"][ok])/(2*h)
    grad[~valid]=np.nan;check_output(grad[valid])
    return {"E_V_m":grad,"valid":valid}

def ampere_circle(current_A,radius_m,mu=MU0,order=128):
    """Periodic quadrature of the actual wire field, oriented counterclockwise about +z."""
    r=scalar(radius_m,"radius",positive=True);n=integer(order,"order",8,4096)
    theta=np.arange(n)*2*np.pi/n
    p=np.stack((r*np.cos(theta),r*np.sin(theta),np.zeros(n)),axis=1)
    tangent=np.stack((-np.sin(theta),np.cos(theta),np.zeros(n)),axis=1)
    h=wire(p,current_A,mu=mu)["H_A_m"]
    return float(np.sum(h*tangent)*2*np.pi*r/n)
