"""Conservative cell-centred finite volume on a rectangular SI cross-section."""
import numpy as np
from time import perf_counter
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from .constants import EPS0, MU0
from .validation import DomainError, ResourceLimit, finite, scalar, native, check_output, integer
from .resources import scalar_estimate

SIDES=("xmin","xmax","ymin","ymax")

def scalar_fv(length_m, cells, coefficient, density, boundaries, gauge=(0,0), origin_m=(0,0), profile=None):
    start=perf_counter() if profile is not None else 0.
    length=finite(length_m,"length"); origin=finite(origin_m,"origin")
    if length.shape!=(2,) or origin.shape!=(2,) or np.any(length<=0): raise DomainError("rectangle")
    if len(cells)!=2: raise DomainError("cells")
    nx,ny=[integer(v,"cells",2,2048) for v in cells]
    scalar_estimate((nx,ny))
    dx,dy=length/[nx,ny]; shape=(nx,ny)
    k=native(coefficient,shape,"coefficient",positive=True)
    rho=native(density,shape,"density")
    if set(boundaries)!=set(SIDES): raise DomainError("exactly four boundary faces required")
    bc={}
    for side in SIDES:
        b=boundaries[side]
        if set(b)-{"kind","value","label"} or b.get("kind") not in {"dirichlet","neumann"}:
            raise DomainError("boundary kind/keys")
        bc[side]=(b["kind"],scalar(b["value"],side),b.get("label",side))
    # Shift the scalar reference before assembly; flux is invariant under gauge shifts.
    reference=next((v for kind,v,_ in bc.values() if kind=="dirichlet"),0.0)
    bc={side:(kind,v-reference if kind=="dirichlet" else v,label) for side,(kind,v,label) in bc.items()}
    idx=np.arange(nx*ny).reshape(shape)
    diag=np.zeros(shape); rhs=rho*dx*dy
    rows=[]; cols=[]; vals=[]
    gx=dy/(dx/2/k[:-1]+dx/2/k[1:]); gy=dx/(dy/2/k[:,:-1]+dy/2/k[:,1:])
    for g,l,rr in [(gx,idx[:-1],idx[1:]),(gy,idx[:,:-1],idx[:,1:])]:
        np.add.at(diag.ravel(),l.ravel(),g.ravel())
        np.add.at(diag.ravel(),rr.ravel(),g.ravel())
        rows.extend([l.ravel(),rr.ravel()]); cols.extend([rr.ravel(),l.ravel()]); vals.extend([-g.ravel(),-g.ravel()])
    faces={"xmin":((0,slice(None)),dy,dx),"xmax":((-1,slice(None)),dy,dx),
           "ymin":((slice(None),0),dx,dy),"ymax":((slice(None),-1),dx,dy)}
    has_dir=False
    for side,(sl,area,h) in faces.items():
        kind,value,_=bc[side]
        if kind=="dirichlet":
            has_dir=True; g=2*k[sl]*area/h; diag[sl]+=g; rhs[sl]+=g*value
        else: rhs[sl]-=area*value
    rows.append(idx.ravel()); cols.append(idx.ravel()); vals.append(diag.ravel())
    A=coo_matrix((np.concatenate(vals),(np.concatenate(rows),np.concatenate(cols))),shape=(nx*ny,nx*ny)).tocsr()
    b=rhs.ravel()
    check_output(A.data,b)
    if np.any(diag<=0):raise DomainError("unrepresentable FV coefficient")
    if profile is not None:profile['setup_assembly_s']=perf_counter()-start;start=perf_counter()
    if has_dir and not np.any(b):
        u=np.zeros(shape)
    elif has_dir:
        u=spsolve(A,b).reshape(shape)
    else:
        scale=max(np.sum(abs(rho))*dx*dy,sum(abs(bc[s][1])*faces[s][1]*len(idx[faces[s][0]]) for s in SIDES),1e-300)
        if abs(b.sum())>1e-12*scale: raise DomainError("incompatible pure Neumann net source/flux")
        if len(gauge)!=2: raise DomainError("gauge")
        i=integer(gauge[0],"gauge x",0,nx-1); j=integer(gauge[1],"gauge y",0,ny-1)
        keep=np.arange(nx*ny)!=idx[i,j]; flat=np.zeros(nx*ny)
        flat[keep]=spsolve(A[keep][:,keep],b[keep]); u=flat.reshape(shape)
    if profile is not None:profile['solve_s']=perf_counter()-start;start=perf_counter()
    check_output(u)
    fx=np.empty((nx+1,ny)); fy=np.empty((nx,ny+1))
    fx[1:-1]=gx*(u[:-1]-u[1:])/dy; fy[:,1:-1]=gy*(u[:,:-1]-u[:,1:])/dx
    outward={}
    energy=0.5*(np.sum(gx*(u[:-1]-u[1:])**2)+np.sum(gy*(u[:,:-1]-u[:,1:])**2))
    electrode={}
    for side,(sl,area,h) in faces.items():
        kind,value,label=bc[side]
        if kind=="dirichlet":
            normal=2*k[sl]*(u[sl]-value)/h
            energy+=0.5*np.sum(2*k[sl]*area/h*(u[sl]-value)**2)
            electrode[label]=electrode.get(label,0.0)-float(np.sum(normal)*area)
        else: normal=np.full(u[sl].shape,value)
        outward[side]=float(normal.sum()*area)
        if side=="xmin": fx[0]=-normal
        elif side=="xmax": fx[-1]=normal
        elif side=="ymin": fy[:,0]=-normal
        else: fy[:,-1]=normal
    residual=np.diff(fx,axis=0)*dy+np.diff(fy,axis=1)*dx-rho*dx*dy
    scale=max(np.max(abs(fx))*dy,np.max(abs(fy))*dx,np.max(abs(rho))*dx*dy,
              np.finfo(float).tiny)
    # Normalization uses physical face/source scales and a declared representability floor.
    denom=max(scale,np.finfo(float).tiny)
    normalized=float(np.max(abs(residual))/denom)
    check_output(fx,fy,residual)
    # Independent global and original pinned-row residuals are published separately.
    global_balance=float(sum(outward.values())-rho.sum()*dx*dy)
    global_scale=max(sum(abs(v) for v in outward.values()),float(np.sum(abs(rho))*dx*dy),np.finfo(float).tiny)
    normalized_global=abs(global_balance)/global_scale if global_scale>np.finfo(float).tiny else 0.
    pinned_residual=None if has_dir else float(residual[i,j])
    if normalized>1e-10: raise FloatingPointError(f"FV residual {normalized:g}")
    # Reconstruct the normal derivative using each cell's own coefficient.
    gradx=-(fx[:-1]+fx[1:])/(2*k); grady=-(fy[:,:-1]+fy[:,1:])/(2*k)
    check_output(u+reference,gradx,grady,np.asarray(energy))
    if profile is not None:profile["diagnostics_s"]=perf_counter()-start
    return {"potential":u+reference,"relative_potential":u,"flux_x":fx,"flux_y":fy,"grad_x":gradx,"grad_y":grady,
            "coefficient":k,"residual":residual,"normalized_residual":normalized,"residual_scale":float(denom),
            "boundary_outward":outward,"global_balance":global_balance,"normalized_global_balance":normalized_global,
            "pinned_row_residual":pinned_residual,
            "electrode_charge":electrode,"energy_quadratic":float(energy),
            "x_m":origin[0]+(np.arange(nx)+.5)*dx,"y_m":origin[1]+(np.arange(ny)+.5)*dy,
            "dx_m":float(dx),"dy_m":float(dy),"matrix":A}

def electrostatic(length_m,cells,eps=EPS0,rho=0.,boundaries=None,**kwargs):
    if boundaries is None: raise DomainError("boundaries required")
    s=scalar_fv(length_m,cells,eps,rho,boundaries,**kwargs)
    terms=[b for b in boundaries.values() if b["kind"]=="dirichlet"]
    groups={}
    for side,b in boundaries.items():
        if b["kind"]=="dirichlet":
            label=b.get("label",side)
            if label in groups and groups[label]!=b["value"]: raise DomainError("inconsistent electrode voltage")
            groups[label]=b["value"]
    C=None
    insulated=all(b["kind"]=="dirichlet" or b["value"]==0 for b in boundaries.values())
    if len(groups)==2 and np.all(np.asarray(rho)==0) and insulated:
        high=max(groups,key=groups.get); delta=max(groups.values())-min(groups.values())
        if delta>0: C=s["electrode_charge"][high]/delta
    k=s["coefficient"];fx=s["flux_x"];fy=s["flux_y"]
    return {**s,"phi_V":s["potential"],"D_x_C_m2":fx,"D_y_C_m2":fy,
            "E_interface_x_left_V_m":fx[1:-1]/k[:-1],"E_interface_x_right_V_m":fx[1:-1]/k[1:],
            "E_interface_y_lower_V_m":fy[:,1:-1]/k[:,:-1],"E_interface_y_upper_V_m":fy[:,1:-1]/k[:,1:],
            "E_x_V_m":-s["grad_x"],"E_y_V_m":-s["grad_y"],
            "capacitance_F_m":C,"energy_J_m":s["energy_quadratic"] if insulated else None}

def magnetostatic(length_m,cells,mu=MU0,J_z=0.,boundaries=None,**kwargs):
    if boundaries is None: raise DomainError("boundaries required")
    m=finite(mu,"mu")
    if np.any(m<=0): raise DomainError("mu")
    s=scalar_fv(length_m,cells,1/m,J_z,boundaries,**kwargs)
    a=s["relative_potential"]; dx=s["dx_m"]; dy=s["dy_m"]
    # Separate compatible curl: bilinear interior vertices; impose known
    # Dirichlet faces on boundary vertices, average corner traces if they differ.
    p=np.pad(a,1,mode="edge")
    av=(p[:-1,:-1]+p[1:,:-1]+p[:-1,1:]+p[1:,1:])/4
    reference=next((float(b["value"]) for side in SIDES for b in [boundaries[side]] if b["kind"]=="dirichlet"),0.)
    corners={}
    for side,sl,ends in [("xmin",(0,slice(1,-1)),[(0,0),(0,-1)]),("xmax",(-1,slice(1,-1)),[(-1,0),(-1,-1)]),("ymin",(slice(1,-1),0),[(0,0),(-1,0)]),("ymax",(slice(1,-1),-1),[(0,-1),(-1,-1)])]:
        b=boundaries[side]
        if b["kind"]=="dirichlet":
            value=float(b["value"])-reference;av[sl]=value
            for corner in ends:corners.setdefault(corner,[]).append(value)
    for corner,values in corners.items():av[corner]=float(np.mean(values))
    bx=np.diff(av,axis=1)/dy; by=-np.diff(av,axis=0)/dx
    div=np.diff(bx,axis=0)/dx+np.diff(by,axis=1)/dy
    return {**s,"A_z_T_m":s["potential"],"H_y_A_m":s["flux_x"],"H_x_A_m":-s["flux_y"],
            "B_x_T":s["grad_y"],"B_y_T":-s["grad_x"],
            "B_x_compatible_T":bx,"B_y_compatible_T":by,"div_B_T_m":div,"compatible_A_z_T_m":av+reference,
            "compatible_curl_method":"bilinear interior vertices, known Dirichlet boundary traces, edge extrapolation elsewhere; differing corner traces averaged",
            "energy_J_m":s["energy_quadratic"] if all(b["kind"]=="dirichlet" or b["value"]==0 for b in boundaries.values()) else None}
