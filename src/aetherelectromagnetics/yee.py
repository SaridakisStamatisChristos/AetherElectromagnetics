"""Reference SI Yee time stepping; native electric integer and magnetic half times."""
import numpy as np
from time import perf_counter
from math import isfinite
from .constants import EPS0,MU0
from .backends import select
from .validation import DomainError,ResourceLimit,finite,scalar,integer,native,check_output

def _settings(length, intervals, steps, stride, safety, dimensions, save_indices=None):
    n=tuple(integer(i,"intervals",2,512 if dimensions==2 else 65536) for i in intervals)
    count=integer(steps,"steps",1,20000)
    stride=integer(stride,"stride",1,count)
    schedule=set(range(0,count+1,stride))|{count}
    if save_indices is not None:
        requested=tuple(integer(i,"save index",0,count) for i in save_indices)
        if not requested or requested!=tuple(sorted(set(requested))) or requested[0]!=0 or requested[-1]!=count:raise DomainError("save indices must be sorted unique and include endpoints")
        schedule=set(requested)
    frames=len(schedule)
    if frames>200: raise ResourceLimit("maximum 200 saved states")
    lengths=finite(length,"length")
    if lengths.shape!=(dimensions,) or np.any(lengths<=0): raise DomainError("positive lengths required")
    h=lengths/np.asarray(n)
    if np.prod(np.asarray(n)+1)*8*(frames*(3 if dimensions==2 else 2)+30)>256*1024**2:
        raise ResourceLimit("estimated native storage exceeds 256 MiB")
    s=scalar(safety,"safety",positive=True)
    if s>1: raise DomainError("safety <=1")
    return n,count,schedule,h,s

def _dt(eps, mus, spacing, safety, dt):
    v=1/np.sqrt(np.min(eps)*min(np.min(m) for m in mus))
    limit=1/(v*np.sqrt(np.sum(1/np.asarray(spacing)**2)))
    if not np.isfinite(limit) or limit<=0: raise DomainError("unrepresentable CFL")
    chosen=safety*limit if dt is None else scalar(dt,"dt",positive=True)
    if chosen>safety*limit*(1+4*np.finfo(float).eps): raise DomainError("CFL timestep exceeds conservative bound")
    return float(chosen),float(limit)

def _source_array(source, t, shape):
    return np.zeros(shape) if source is None else native(source(t),shape,"impressed current")

def dispersion_1d(k,dx,dt,eps=EPS0,mu=MU0):
    v=1/np.sqrt(scalar(eps,"eps",positive=True)*scalar(mu,"mu",positive=True))
    dx=scalar(dx,"dx",positive=True); dt=scalar(dt,"dt",positive=True)
    if v*dt/dx>1: raise DomainError("unstable dispersion")
    return 2/dt*np.arcsin(v*dt/dx*np.sin(finite(k,"k")*dx/2))

def dispersion_tmz(kx,ky,dx,dy,dt,eps=EPS0,mu=MU0):
    v=1/np.sqrt(scalar(eps,"eps",positive=True)*scalar(mu,"mu",positive=True))
    dx=scalar(dx,"dx",positive=True);dy=scalar(dy,"dy",positive=True);dt=scalar(dt,"dt",positive=True)
    if v*dt*np.hypot(1/dx,1/dy)>1: raise DomainError("unstable dispersion")
    return 2/dt*np.arcsin(v*dt*np.hypot(np.sin(kx*dx/2)/dx,np.sin(ky*dy/2)/dy))

def yee1d(length_m, intervals, steps, stride=1, boundary="periodic", eps=EPS0, mu=MU0,
          sigma=0., dt=None, safety=.95, E0=0., Hminus=None, current=None, mode=None,
          cancel=None, progress=None,save_indices=None,profile=None,backend="numpy"):
    clock=perf_counter if profile is not None else lambda:0.
    start=clock();diag_s=step_s=output_s=0.
    if boundary not in ("periodic","pec"): raise DomainError("boundary must be periodic or pec")
    (n,),steps,schedule,(dx,),safety=_settings([length_m],[intervals],steps,stride,safety,1,save_indices)
    es=(n if boundary=="periodic" else n+1,); hs=(n,)
    ep=native(eps,es,"eps",positive=True); m=native(mu,hs,"mu",positive=True)
    sig=native(sigma,es,"sigma",nonnegative=True)
    dt,limit=_dt(ep,[m],[dx],safety,dt)
    x=np.arange(es[0])*dx; xh=(np.arange(n)+.5)*dx
    def grad(e): return (np.roll(e,-1)-e)/dx if boundary=="periodic" else np.diff(e)/dx
    def curl(h):
        if boundary=="periodic":return -(h-np.roll(h,1))/dx
        result=np.zeros(es); result[1:-1]=-np.diff(h)/dx
        return result
    e=native(E0,es,"E0")
    if mode is not None:
        kindex=integer(mode,"mode",1,n-1 if boundary=="pec" else max(1,(n-1)//2))
        if not (np.all(ep==ep[0]) and np.all(m==m[0]) and np.all(sig==0)): raise DomainError("mode requires homogeneous lossless medium")
        if Hminus is not None: raise DomainError("mode and explicit Hminus are exclusive")
        k=(2 if boundary=="periodic" else 1)*np.pi*kindex/length_m
        if boundary=="periodic":
            w=dispersion_1d(k,dx,dt,ep[0],m[0])
            e=np.cos(k*x); hm=np.sqrt(ep[0]/m[0])*np.cos(k*xh+w*dt/2)
        else:
            e=np.sin(k*x); e[[0,-1]]=0
            hm=.5*dt/m*grad(e)
    else:
        hm=.5*dt/m*grad(e) if Hminus is None else native(Hminus,hs,"Hminus")
    if boundary=="pec" and np.any(e[[0,-1]]!=0): raise DomainError("PEC initial E endpoints must be zero")
    a=(ep-sig*dt/2)/(ep+sig*dt/2); b=dt/(ep+sig*dt/2)
    # Constant coefficient and zero-source storage are shared across steps.
    h_step=dt/m
    zero_current=np.zeros(es) if current is None else None
    est=[]; hst=[]; times=[]; energies=[]; work=[0.]; loss=[0.]; loss_map=np.zeros(es)
    kernels=select(backend)
    if kernels is not None:
        e,hm,ep,m,h_step,a,b,sig=map(np.ascontiguousarray,(e,hm,ep,m,h_step,a,b,sig))
        hp=np.empty_like(hm)
        new=np.zeros_like(e)
    status="OK";setup_s=clock()-start
    fused_s=0.
    for j in range(steps+1):
        start=clock()
        if kernels is None:
            hp=hm-h_step*grad(e)
            step_s+=clock()-start;start=clock()
            energy=.5*dx*(np.sum(ep*e*e)+np.sum(m*hm*hp))
            check_output(e,hm,hp,np.asarray(energy))
            diag_s+=clock()-start
        else:
            energy=kernels.magnetic_1d(e,hm,hp,ep,m,h_step,dx,boundary=="periodic")
            fused_s+=clock()-start
        energies.append(float(energy))
        start=clock()
        if j in schedule:
            est.append(e.copy()); hst.append(hm.copy()); times.append(j*dt)
        output_s+=clock()-start
        if j==steps: break
        if cancel is not None and cancel():
            status="CANCELLED"; break
        start=clock()
        J=zero_current if current is None else _source_array(current,(j+.5)*dt,es)
        if boundary=="pec" and np.any(J[[0,-1]]!=0): raise DomainError("PEC endpoint source")
        if kernels is None:
            new=a*e+b*(curl(hp)-J)
            if boundary=="pec":new[[0,-1]]=0
            step_s+=clock()-start;start=clock()
            mid=(e+new)/2
            work.append(work[-1]-float(dt*dx*np.sum(J*mid)))
            incremental=dt*sig*mid*mid;loss_map+=incremental
            loss.append(loss[-1]+float(dx*np.sum(incremental)))
            diag_s+=clock()-start
            e,hm=new,hp
        else:
            w,q=kernels.electric_1d(e,hp,new,a,b,sig,np.ascontiguousarray(J),loss_map,dt,dx,boundary=="periodic")
            work.append(work[-1]+w)
            loss.append(loss[-1]+q)
            if not isfinite(work[-1]) or not isfinite(loss[-1]):
                raise FloatingPointError("nonfinite defined output")
            e,new=new,e
            hm,hp=hp,hm
            fused_s+=clock()-start
        if progress is not None: progress(j+1,steps)
    start=clock()
    en=np.asarray(energies); work=np.asarray(work[:len(en)]); loss=np.asarray(loss[:len(en)])
    result={"status":status,"E_y_V_m":np.asarray(est),"H_z_A_m":np.asarray(hst),
            "x_E_m":x,"x_H_m":xh,"time_E_s":np.asarray(times),"time_H_s":np.asarray(times)-dt/2,
            "diagnostic_time_s":np.arange(len(en))*dt,"modified_energy_J_m2":en,"source_work_J_m2":work,
            "joule_J_m2":loss,"boundary_energy_flux_J_m2":np.zeros_like(en),"joule_density_J_m3":loss_map,"closure_J_m2":en-en[0]-work+loss,"dt_s":dt,"cfl_ratio":dt/limit,
            "boundary":boundary,"energy_model":"modified staggered energy per transverse area"}
    if profile is not None:
        profile.update(setup_s=setup_s,step_s=step_s,diagnostics_s=diag_s,output_s=output_s+clock()-start)
        if kernels is not None:profile['fused_step_diagnostics_s']=fused_s
    return result

def tmz2d(length_m, intervals, steps, stride=1, eps=EPS0, mu_x=MU0, mu_y=MU0,
          sigma=0., dt=None,safety=.95,E0=0.,Hxminus=None,Hyminus=None,current=None,
          mode=None,cancel=None,progress=None,save_indices=None,profile=None,backend="numpy"):
    clock=perf_counter if profile is not None else lambda:0.
    start=clock();diag_s=step_s=output_s=0.
    (nx,ny),steps,schedule,(dx,dy),safety=_settings(length_m,intervals,steps,stride,safety,2,save_indices)
    es=(nx+1,ny+1); xs=(nx+1,ny); ys=(nx,ny+1)
    ep=native(eps,es,"eps",positive=True); mx=native(mu_x,xs,"mu_x",positive=True)
    my=native(mu_y,ys,"mu_y",positive=True); sig=native(sigma,es,"sigma",nonnegative=True)
    dt,limit=_dt(ep,[mx,my],[dx,dy],safety,dt)
    x=np.arange(nx+1)*dx; y=np.arange(ny+1)*dy
    e=native(E0,es,"E0")
    if mode is not None:
        if len(mode)!=2 or Hxminus is not None or Hyminus is not None: raise DomainError("mode conflicts")
        mode_x=integer(mode[0],"mode x",1,nx-1);mode_y=integer(mode[1],"mode y",1,ny-1)
        if not(np.all(ep==ep.flat[0]) and np.all(mx==mx.flat[0]) and np.all(my==mx.flat[0]) and np.all(sig==0)):
            raise DomainError("mode requires homogeneous isotropic lossless medium")
        e=np.sin(mode_x*np.pi*x[:,None]/length_m[0])*np.sin(mode_y*np.pi*y[None,:]/length_m[1])
        e[[0,-1],:]=0;e[:,[0,-1]]=0
    if np.any(e[[0,-1],:]!=0) or np.any(e[:,[0,-1]]!=0): raise DomainError("PEC initial E boundary")
    def gx(a):return np.diff(a,axis=0)/dx
    def gy(a):return np.diff(a,axis=1)/dy
    hx=.5*dt/mx*gy(e) if Hxminus is None else native(Hxminus,xs,"Hxminus")
    hy=-.5*dt/my*gx(e) if Hyminus is None else native(Hyminus,ys,"Hyminus")
    initial_div=gx(mx*hx)+gy(my*hy)
    scale=max(float(np.max(abs(mx*hx)))/dx,float(np.max(abs(my*hy)))/dy,np.finfo(float).tiny)
    if np.max(abs(initial_div))>1e-10*scale:raise DomainError("initial B violates native discrete divergence")
    a=(ep-sig*dt/2)/(ep+sig*dt/2); b=dt/(ep+sig*dt/2)
    # Hoist coefficients and interior slice; do not change diagnostics or update order.
    hx_step=dt/mx; hy_step=dt/my
    zero_current=np.zeros(es) if current is None else None
    sl=(slice(1,-1),slice(1,-1))
    est=[]; xst=[]; yst=[]; times=[]; energies=[]; divergences=[]; work=[0.]; loss=[0.]; loss_map=np.zeros(es)
    kernels=select(backend)
    if kernels is not None:
        e,hx,hy,ep,mx,my,hx_step,hy_step,a,b,sig=map(np.ascontiguousarray,
            (e,hx,hy,ep,mx,my,hx_step,hy_step,a,b,sig))
        px=np.empty_like(hx);py=np.empty_like(hy);new=np.zeros_like(e)
    status="OK";setup_s=clock()-start
    fused_s=0.
    for j in range(steps+1):
        start=clock()
        if kernels is None:
            px=hx-hx_step*gy(e); py=hy+hy_step*gx(e)
            step_s+=clock()-start;start=clock()
            bx=mx*hx; by=my*hy
            energy=.5*dx*dy*(np.sum(ep*e*e)+np.sum(bx*px)+np.sum(by*py))
            div=gx(bx)+gy(by)
            del bx,by
            check_output(e,hx,hy,px,py,div,np.asarray(energy))
            divergence=float(np.max(abs(div)))
            diag_s+=clock()-start
        else:
            energy,divergence=kernels.magnetic_2d(e,hx,hy,px,py,ep,mx,my,hx_step,hy_step,dx,dy)
            fused_s+=clock()-start
        energies.append(float(energy));divergences.append(divergence)
        start=clock()
        if j in schedule:
            est.append(e.copy());xst.append(hx.copy());yst.append(hy.copy());times.append(j*dt)
        output_s+=clock()-start
        if j==steps:break
        if cancel is not None and cancel():status="CANCELLED";break
        start=clock()
        J=zero_current if current is None else _source_array(current,(j+.5)*dt,es)
        if np.any(J[[0,-1],:]!=0) or np.any(J[:,[0,-1]]!=0):raise DomainError("PEC boundary source")
        if kernels is None:
            new=np.zeros_like(e)
            new[sl]=a[sl]*e[sl]+b[sl]*(gx(py)[:,1:-1]-gy(px)[1:-1,:]-J[sl])
            step_s+=clock()-start;start=clock()
            mid=(e+new)/2
            work.append(work[-1]-float(dt*dx*dy*np.sum(J*mid)))
            incremental=dt*sig*mid*mid;loss_map+=incremental
            loss.append(loss[-1]+float(dx*dy*np.sum(incremental)))
            diag_s+=clock()-start
            e,hx,hy=new,px,py
        else:
            w,q=kernels.electric_2d(e,px,py,new,a,b,sig,np.ascontiguousarray(J),loss_map,dt,dx,dy)
            work.append(work[-1]+w);loss.append(loss[-1]+q)
            if not isfinite(work[-1]) or not isfinite(loss[-1]):
                raise FloatingPointError("nonfinite defined output")
            e,new=new,e
            hx,px=px,hx
            hy,py=py,hy
            fused_s+=clock()-start
        if progress is not None:progress(j+1,steps)
    start=clock()
    en=np.asarray(energies);work=np.asarray(work[:len(en)]);loss=np.asarray(loss[:len(en)])
    result={"status":status,"E_z_V_m":np.asarray(est),"H_x_A_m":np.asarray(xst),"H_y_A_m":np.asarray(yst),
            "x_E_m":x,"y_E_m":y,"x_Hy_m":x[:-1]+dx/2,"y_Hx_m":y[:-1]+dy/2,
            "time_E_s":np.asarray(times),"time_H_s":np.asarray(times)-dt/2,
            "diagnostic_time_s":np.arange(len(en))*dt,"modified_energy_J_m":en,
            "source_work_J_m":work,"joule_J_m":loss,"boundary_energy_flux_J_m":np.zeros_like(en),"joule_density_J_m3":loss_map,"closure_J_m":en-en[0]-work+loss,
            "max_div_B_T_m":np.asarray(divergences),"dt_s":dt,"cfl_ratio":dt/limit,
            "boundary":"pec","energy_model":"modified staggered energy per invariant z length"}
    if profile is not None:
        profile.update(setup_s=setup_s,step_s=step_s,diagnostics_s=diag_s,output_s=output_s+clock()-start)
        if kernels is not None:profile['fused_step_diagnostics_s']=fused_s
    return result
