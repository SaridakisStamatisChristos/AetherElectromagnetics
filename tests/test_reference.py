import numpy as np
import pytest
from aetherelectromagnetics.constants import EPS0,MU0,C0
from aetherelectromagnetics.analytic import (coulomb,uniform_e,dipole_far,sphere_flux,fieldline,wire,
    loop,loop_axis,magnetic_force,interface,plane_wave)
from aetherelectromagnetics.fv import scalar_fv,electrostatic,magnetostatic
from aetherelectromagnetics.yee import yee1d,tmz2d,dispersion_1d,dispersion_tmz
from aetherelectromagnetics.validation import DomainError,ResourceLimit

def bc(left=0,right=0,insulated=False):
    return {s:{"kind":"neumann" if insulated and s[0]=="y" else "dirichlet",
               "value":left if s=="xmin" else right if s=="xmax" else 0}
            for s in ("xmin","xmax","ymin","ymax")}

@pytest.mark.reference
def test_F01_F03():
    assert C0*C0*EPS0*MU0==pytest.approx(1,rel=2e-15)
    p=np.array([[2.,0,0],[0,0,0]])
    a=coulomb(p,[[0,0,0]],[3.],eps=2.)
    np.testing.assert_allclose(a["E_V_m"][0],[3/(32*np.pi),0,0])
    assert not a["valid"][1] and np.isnan(a["phi_V"][1])
    rng=np.random.default_rng(42)
    for _ in range(50):
        p=rng.normal(size=(8,3));pos=rng.normal(size=(2,3));q=rng.normal(size=2)
        Q,_=np.linalg.qr(rng.normal(size=(3,3)))
        a=coulomb(p,pos,q,eps=1); b=coulomb(p@Q,pos@Q,q,eps=1)
        np.testing.assert_allclose(a["E_V_m"]@Q,b["E_V_m"],rtol=1e-11,atol=1e-13)
        c=coulomb(p,pos,-q,eps=1)
        np.testing.assert_allclose(c["phi_V"],-a["phi_V"])
    np.testing.assert_allclose(uniform_e([[1,2,3]], [1,-2,3])["phi_V"],[-6.])

@pytest.mark.reference
def test_F04_F05():
    p=np.array([[5.,0,0],[10,0,0],[20,0,0]])
    a=coulomb(p,[[.5,0,0],[-.5,0,0]],[1,-1],eps=1)["phi_V"]
    b=dipole_far(p,[1,0,0],eps=1)["phi_V"]
    assert np.all(np.diff(abs(a/b-1))<0)
    assert sphere_flux([0,0,0],1,[[0,0,0]],[2.],eps=3)==pytest.approx(2,rel=1e-12)
    path,reason=fieldline(lambda p:uniform_e(p,[0,0,0]),[0,0,0],[[-1]*3,[1]*3],.1)
    assert len(path)==1 and reason=="low_field"

@pytest.mark.reference
def test_F06_F08_F15():
    errors=[];magerrors=[]
    for n in (16,32,64):
        x=(np.arange(n)+.5)/n; exact=np.sin(np.pi*x[:,None])*np.sin(np.pi*x[None,:])
        rho=2*np.pi**2*exact
        a=scalar_fv([1,1],[n,n],1,rho,bc())
        errors.append(np.linalg.norm(a["potential"]-exact)/np.linalg.norm(exact))
        assert a["normalized_residual"]<1e-10
        assert (a["matrix"]-a["matrix"].T).nnz==0
        assert np.all(a["matrix"].data[a["matrix"].data<0]<0)
        m=magnetostatic([1,1],[n,n],mu=2,J_z=rho/2,boundaries=bc())
        magerrors.append(np.linalg.norm(m["A_z_T_m"]-exact)/np.linalg.norm(exact))
    assert min(np.log2(np.array(errors[:-1])/errors[1:]))>1.8
    assert min(np.log2(np.array(magerrors[:-1])/magerrors[1:]))>1.8

@pytest.mark.reference
def test_F09_F10():
    k=np.ones((16,12));k[8:]=4
    a=electrostatic([1,1],[16,12],k,0,bc(1,0,True))
    np.testing.assert_allclose(a["D_x_C_m2"],1.6,rtol=1e-10)
    np.testing.assert_allclose(a["E_x_V_m"][:8],1.6,rtol=1e-10)
    np.testing.assert_allclose(a["E_x_V_m"][8:],.4,rtol=1e-10)
    assert a["capacitance_F_m"]==pytest.approx(1.6,rel=1e-10)
    assert a["energy_J_m"]==pytest.approx(.8,rel=1e-10)

@pytest.mark.reference
def test_F11_F14_F17():
    a=wire([[1,0,0],[2,0,0],[0,0,0]],3,mu=2)
    np.testing.assert_allclose(a["B_T"][:2,1],[3/np.pi,1.5/np.pi])
    assert not a["valid"][2]
    v=np.array([1.,2.,3.]);b=np.array([-4.,5.,6.]);F=magnetic_force(2,v,b)
    assert abs(F@v)+abs(F@b)<1e-12
    errors=[]
    for n in [32,64,128,256]:
        a=loop([[0,0,.7]],1,1,mu=1,segments=n)["B_T"][0,2]
        errors.append(abs(a-.5/(1+.7**2)**1.5))
    assert min(np.log2(np.array(errors[:-1])/errors[1:]))>1.8
    z=np.array([5,10,20]);assert np.all(np.diff(abs(loop_axis(z,1,1,1)/(.5/z**3)-1))<0)
    th=np.arange(128)*2*np.pi/128;r=.7
    p=np.stack([r*np.cos(th),r*np.sin(th),np.zeros_like(th)],axis=1)
    h=wire(p,3,mu=2)["H_A_m"];t=np.stack([-np.sin(th),np.cos(th),np.zeros_like(th)],axis=1)
    assert np.sum(h*t)*r*2*np.pi/128==pytest.approx(3)

@pytest.mark.reference
def test_F16():
    boundaries={s:{"kind":"neumann","value":0} for s in bc()}
    J=np.zeros((8,6));J[2,2]=1;J[5,3]=-1
    a=magnetostatic([1,2],[8,6],1,J,boundaries,gauge=(0,0))
    b=magnetostatic([1,2],[8,6],1,J,boundaries,gauge=(7,5))
    np.testing.assert_allclose(a["B_x_T"],b["B_x_T"],atol=1e-13)
    assert np.max(abs(a["div_B_T_m"]))<1e-12
    with pytest.raises(DomainError):scalar_fv([1,2],[8,6],1,1,boundaries)

@pytest.mark.reference
def test_F18_F20():
    a=plane_wave([[0,0,0]],.25,1,polarization=[1,1j],eps=1,mu=4)
    np.testing.assert_allclose(a["E_V_m"],[[0,1,0]],atol=1e-14)
    np.testing.assert_allclose(a["H_A_m"],[[-.5,0,0]],atol=1e-14)
    for x,y in np.random.default_rng(0).uniform(.1,10,(40,2)):
        b=interface(x,y);assert b["R"]+b["T"]==pytest.approx(1,rel=1e-14)
    assert interface(1,1)["r"]==0 and interface(1,pec=True)["r"]==-1

@pytest.mark.reference
def test_F21_F23():
    n=64;dt=.6/n
    a=yee1d(1,n,100,stride=5,eps=1,mu=1,dt=dt,mode=1)
    w=2/dt*np.arcsin(.6*np.sin(np.pi/n))
    np.testing.assert_allclose(a["E_y_V_m"][-1],np.cos(2*np.pi*np.arange(n)/n-w*100*dt),atol=1e-12)
    en=a["modified_energy_J_m2"];assert np.ptp(en)/en[0]<1e-10
    errors=[]
    for n in (32,64,128):
        errors.append(abs(dispersion_1d(2*np.pi,1/n,.6/n,1,1)-2*np.pi))
    assert min(np.log2(np.array(errors[:-1])/errors[1:]))>1.8
    b=yee1d(1,32,20,boundary="pec",eps=1,mu=1,mode=1)
    assert np.all(b["E_y_V_m"][:,[0,-1]]==0)

@pytest.mark.reference
def test_F24_F25():
    a=yee1d(1,10,40,eps=2,mu=1,sigma=.8,dt=.1,E0=3)
    decay=(2-.8*.1/2)/(2+.8*.1/2)
    np.testing.assert_allclose(a["E_y_V_m"][-1],3*decay**40,rtol=1e-12)
    assert np.max(abs(a["closure_J_m2"]))<1e-11
    b=yee1d(1,10,10,eps=2,mu=1,dt=.1,current=lambda t:3)
    assert np.max(abs(b["closure_J_m2"]))<1e-12

@pytest.mark.reference
def test_F26_F28():
    nx,ny=24,18;dx,dy=1/nx,2/ny;dt=.6/np.hypot(1/dx,1/dy)
    a=tmz2d([1,2],[nx,ny],100,stride=5,eps=1,mu_x=1,mu_y=1,dt=dt,mode=[1,1])
    w=2/dt*np.arcsin(dt*np.hypot(np.sin(np.pi*dx/2)/dx,np.sin(np.pi*dy/4)/dy))
    exact=np.sin(np.pi*np.arange(nx+1)[:,None]*dx)*np.sin(np.pi/2*np.arange(ny+1)[None,:]*dy)*np.cos(w*100*dt)
    np.testing.assert_allclose(a["E_z_V_m"][-1],exact,atol=1e-12)
    en=a["modified_energy_J_m"];assert np.ptp(en)/en[0]<1e-10
    assert np.max(a["max_div_B_T_m"])<1e-11
    with pytest.raises(DomainError):tmz2d([10,10],[10,10],1,eps=1,mu_x=1,mu_y=1,dt=.9)

def test_adversarial():
    with pytest.raises(DomainError):coulomb([[0,0,np.nan]],[[0,0,0]],[1])
    with pytest.raises(DomainError):wire([[0,0,0]],1,axis=[0,0,0])
    with pytest.raises(DomainError):loop([[0,0,0]],0,1)
    with pytest.raises(DomainError):yee1d(1,10,5,eps=-1)
    with pytest.raises(ResourceLimit):yee1d(1,10,1000)
    with pytest.raises(DomainError):yee1d(1,10,5,boundary="pec",E0=1)
    with pytest.raises(DomainError):yee1d(1,10,5,boundary="pec",current=lambda t:1)
    assert yee1d(1,10,5,cancel=lambda:True)["status"]=="CANCELLED"
