"""One individually reportable production-oracle test for every F01–F28."""
import numpy as np
import pytest
from aetherelectromagnetics import *
from aetherelectromagnetics.analytic import magnetic_force
from aetherelectromagnetics.yee import dispersion_1d,dispersion_tmz
from aetherelectromagnetics.validation import DomainError

def bc(left=0.,right=0.,insulated=False):
    return {s:{"kind":"neumann" if insulated and s[0]=="y" else "dirichlet","value":left if s=="xmin" else right if s=="xmax" else 0.} for s in ("xmin","xmax","ymin","ymax")}

def close(a,b,**kw):np.testing.assert_allclose(a,b,**kw)
def manufactured(n,magnetic=False):
    x=(np.arange(n)+.5)/n;u=np.sin(np.pi*x[:,None])*np.sin(np.pi*x[None,:]);source=2*np.pi**2*u
    r=magnetostatic([1,1],[n,n],2,source/2,bc()) if magnetic else electrostatic([1,1],[n,n],1,source,bc())
    return r,u

def layered():
    k=np.ones((16,12));k[8:]=4
    return electrostatic([1,1],[16,12],k,0,bc(1,0,True))

def mode1(n=64):
    return yee1d(1,n,100,stride=5,eps=1,mu=1,dt=.6/n,mode=1)
def mode2():
    return tmz2d([1,2],[24,18],100,stride=5,eps=1,mu_x=1,mu_y=1,dt=.6/np.hypot(24,9),mode=[1,1])

def test_F01_point_charge():
    r=coulomb([[2,0,0],[0,0,0]],[[0,0,0]],[4*np.pi],eps=1)
    close(r["phi_V"][0],.5);close(r["E_V_m"][0],[.25,0,0]);assert not r["valid"][1]

def test_F02_signed_superposition():
    p=np.array([[0,1,0],[2,1,0]]);a=coulomb(p,[[-1,0,0],[1,0,0]],[1,-1],eps=1)
    expected=np.array([sum(q*(x-s)/(4*np.pi*np.linalg.norm(x-s)**3) for q,s in zip([1,-1],np.array([[-1,0,0],[1,0,0]]))) for x in p])
    close(a["E_V_m"],expected,atol=1e-14)

def test_F03_uniform_potential_gradient():
    p=np.array([[1.,2.,3.],[2.,4.,8.]])
    close(uniform_e(p,[1,-2,3],reference_V=5)["phi_V"],5-p@[1,-2,3])
    close(potential_gradient(lambda x:uniform_e(x,[1,-2,3]),p,1e-4)["E_V_m"],np.tile([1,-2,3],(2,1)),atol=1e-9)

def test_F04_dipole_asymptotic():
    r=np.array([5.,10.,20.,40.]);p=np.column_stack([r,0*r,0*r])
    exact=(1/(r-.5)-1/(r+.5))/(4*np.pi)
    close(coulomb(p,[[.5,0,0],[-.5,0,0]],[1,-1],eps=1)["phi_V"],exact)
    err=abs(dipole_far(p,[1,0,0],eps=1)["phi_V"]/exact-1)
    close(err[:-1]/err[1:],4,rtol=1e-10)

def test_F05_gauss():
    close(sphere_flux([0,0,0],1,[[.2,0,0],[3,0,0]],[2.,5.],eps=1),2,rtol=1e-10)

def test_F06_manufactured_accuracy():
    a,u=manufactured(16);assert np.sqrt(np.mean((a["phi_V"]-u)**2))<.005

def test_F07_second_order():
    e=[]
    for n in (16,32,64):
        a,u=manufactured(n);e.append(np.linalg.norm(a["phi_V"]-u)/np.linalg.norm(u))
    assert min(np.log2(np.array(e[:-1])/e[1:]))>1.8

def test_F08_independent_flux_residual():
    a,u=manufactured(16);M=a["matrix"].tocoo();off=M.row!=M.col
    assert np.all(M.data[off]<0) and np.all(M.diagonal()>0)
    assert (a["matrix"]-a["matrix"].T).nnz==0
    residual=(np.diff(a["D_x_C_m2"],axis=0)+np.diff(a["D_y_C_m2"],axis=1))*a["dx_m"]-2*np.pi**2*u*a["dx_m"]**2
    close(residual,a["residual"],atol=1e-14);assert np.max(abs(residual))<1e-12

def test_F09_interface_continuity():
    a=layered();close(a["D_x_C_m2"],1.6,rtol=1e-10)
    close(a["E_interface_x_left_V_m"][7],1.6,rtol=1e-10);close(a["E_interface_x_right_V_m"][7],.4,rtol=1e-10)

def test_F10_signed_electrodes_and_energy():
    a=layered();close(a["electrode_charge"]["xmin"],1.6);close(a["electrode_charge"]["xmax"],-1.6)
    close(a["capacitance_F_m"],1.6);close(a["energy_J_m"],.8)

def test_F11_wire_inverse_radius():
    close(wire([[1,0,0],[2,0,0]],2,mu=1)["B_T"],[[0,1/np.pi,0],[0,1/(2*np.pi),0]])

def test_F12_force():
    close(magnetic_force(2,[1,2,3],[4,5,6]),[-6,12,-6])

def test_F13_loop_refinement():
    exact=.5/(1+.7**2)**1.5
    e=[abs(loop([[0,0,.7]],1,1,mu=1,segments=n)["B_T"][0,2]-exact) for n in (32,64,128,256)]
    assert min(np.log2(np.array(e[:-1])/e[1:]))>1.8

def test_F14_magnetic_dipole():
    z=np.array([5.,10.,20.]);p=np.column_stack([0*z,0*z,z])
    far=magnetic_dipole_far(p,[0,0,np.pi],mu=1)["B_T"][:,2]
    close(far,.5/z**3);assert np.all(np.diff(abs(loop_axis(z,1,1,1)/far-1))<0)

def test_F15_magnetic_manufactured():
    e=[]
    for n in (16,32,64):
        a,u=manufactured(n,True);e.append(np.linalg.norm(a["A_z_T_m"]-u)/np.linalg.norm(u))
    assert min(np.log2(np.array(e[:-1])/e[1:]))>1.8

def test_F16_gauge_native_divergence():
    b={s:{"kind":"neumann","value":0} for s in bc()};J=np.zeros((8,6));J[1,2]=1;J[5,3]=-1
    a=magnetostatic([1,2],[8,6],1,J,b,gauge=(0,0));c=magnetostatic([1,2],[8,6],1,J,b,gauge=(7,5))
    close(a["B_x_T"],c["B_x_T"],atol=1e-13)
    div=np.diff(a["B_x_compatible_T"],axis=0)/a["dx_m"]+np.diff(a["B_y_compatible_T"],axis=1)/a["dy_m"]
    assert np.max(abs(div))<1e-12 and abs(a["pinned_row_residual"])<1e-12

def test_F17_ampere():
    close(ampere_circle(3,.7,mu=2),3,rtol=1e-12)

def test_F18_wave_impedance():
    a=plane_wave([[0,0,0]],0,1,polarization=[1,0],eps=1,mu=4)
    close(a["E_V_m"],[[1,0,0]]);close(a["H_A_m"],[[0,.5,0]])
    close(a["average_S_W_m2"],[0,0,.25])

def test_F19_fresnel():
    for a,b in np.random.default_rng(42).uniform(.1,10,(40,2)):
        r=interface(a,b);close(r["r"],(b-a)/(a+b));close(r["t"],2*b/(a+b));close(r["R"]+r["T"],1)
    assert interface(1,pec=True)["r"]==-1

def test_F20_polarization():
    for t in (0,.125,.25,.5,.75):
        a=plane_wave([[0,0,0]],t,1,polarization=[1,1j],eps=1,mu=4)
        close(a["E_V_m"],[[np.cos(2*np.pi*t),np.sin(2*np.pi*t),0]],atol=1e-14)

def test_F21_discrete_mode():
    a=mode1();n=64;dt=.6/n;w=2/dt*np.arcsin(.6*np.sin(np.pi/n))
    close(a["E_y_V_m"][-1],np.cos(2*np.pi*np.arange(n)/n-w*100*dt),atol=1e-12)

def test_F22_staggered_energy():
    a=mode1();dx=1/64;dt=a["dt_s"];e=a["E_y_V_m"];hm=a["H_z_A_m"];hp=hm-dt/dx*(np.roll(e,-1,axis=1)-e)
    energy=.5*dx*np.sum(e**2+hm*hp,axis=1)
    close(energy,a["modified_energy_J_m2"][::5],atol=1e-13);assert np.ptp(energy)<1e-12

def test_F23_dispersion_order():
    e=[];f=[]
    for n in (16,32,64):
        dx=1/n;dt=.6*dx
        e.append(abs(dispersion_1d(2*np.pi,dx,dt,1,1)-2*np.pi))
        f.append(abs(dispersion_tmz(np.pi,np.pi,dx,dx,.6*dx/np.sqrt(2),1,1)-np.sqrt(2)*np.pi))
    for errors in (e,f):assert min(np.log2(np.array(errors[:-1])/errors[1:]))>1.8

def test_F24_passive_decay():
    a=yee1d(1,10,40,eps=2,mu=1,sigma=.8,dt=.1,E0=3)
    close(a["E_y_V_m"][-1],3*((2-.04)/(2+.04))**40);assert np.all(np.diff(a["joule_J_m2"])>=0)

def test_F25_source_work():
    a=yee1d(1,10,10,eps=2,mu=1,dt=.1,current=lambda t:3)
    close(a["E_y_V_m"][-1],-1.5);close(a["source_work_J_m2"][-1],2.25);assert np.max(abs(a["closure_J_m2"]))<1e-12

def test_F26_rectangular_cavity():
    a=mode2();dx=1/24;dy=2/18;dt=a["dt_s"];w=2/dt*np.arcsin(dt*np.hypot(np.sin(np.pi*dx/2)/dx,np.sin(np.pi*dy/4)/dy))
    ref=np.sin(np.pi*np.arange(25)[:,None]*dx)*np.sin(np.pi/2*np.arange(19)[None,:]*dy)*np.cos(w*100*dt)
    close(a["E_z_V_m"][-1],ref,atol=1e-12)

def test_F27_native_divergence():
    a=mode2();div=np.diff(a["H_x_A_m"],axis=1)*24+np.diff(a["H_y_A_m"],axis=2)*9
    assert np.max(abs(div))<1e-11
    assert np.ptp(a["modified_energy_J_m"])/a["modified_energy_J_m"][0]<1e-10

def test_F28_cfl_rejection():
    assert yee1d(10,10,1,eps=1,mu=1,dt=.9)["status"]=="OK"
    with pytest.raises(DomainError):tmz2d([10,10],[10,10],1,eps=1,mu_x=1,mu_y=1,dt=.9)
