import copy
import numpy as np
import pytest
from hypothesis import given,settings,strategies as st
from aetherelectromagnetics import (coulomb,wire,parallel_plates,potential_gradient,ampere_circle,
    magnetic_dipole_far,solve,exchange,save_exchange,load_exchange,validate_exchange)
from aetherelectromagnetics.fv import electrostatic,magnetostatic
from aetherelectromagnetics.yee import yee1d,tmz2d
from aetherelectromagnetics.gallery import example
from aetherelectromagnetics.workspace import canonical,digest,atomic_json,read_json,load_run
from aetherelectromagnetics.validation import DomainError
from test_reference import bc

finite=st.floats(min_value=.1,max_value=10,allow_nan=False,allow_infinity=False)
signed=st.floats(min_value=-10,max_value=10,allow_nan=False,allow_infinity=False)

@settings(max_examples=50,deadline=None,derandomize=True)
@given(r=finite,q=signed,factor=finite)
def test_coulomb_scaling(r,q,factor):
    a=coulomb([[r,0,0]],[[0,0,0]],[q],eps=2)
    b=coulomb([[factor*r,0,0]],[[0,0,0]],[q],eps=2)
    np.testing.assert_allclose(a["phi_V"]/factor,b["phi_V"],rtol=2e-13,atol=1e-14)
    np.testing.assert_allclose(a["E_V_m"]/factor**2,b["E_V_m"],rtol=2e-13,atol=1e-14)

@settings(max_examples=40,deadline=None,derandomize=True)
@given(r=finite,I=signed,angle=st.floats(min_value=-3.14,max_value=3.14,allow_nan=False,allow_infinity=False))
def test_wire_covariance(r,I,angle):
    v=np.array([np.cos(angle),np.sin(angle),0])
    a=wire([r*v],I,mu=2)
    expected=I/(np.pi*r)*np.cross([0,0,1],v)
    np.testing.assert_allclose(a["B_T"][0],expected,atol=1e-13,rtol=1e-12)
    assert ampere_circle(I,r,mu=2)==pytest.approx(I,abs=1e-12)

@settings(max_examples=30,deadline=None,derandomize=True)
@given(k1=finite,k2=finite,V=signed,n=st.integers(4,16))
def test_layered_fv_conservation(k1,k2,V,n):
    k=np.full((2*n,7),k1);k[n:]=k2
    a=electrostatic([2.,1.],[2*n,7],k,0,bc(V,0,True))
    D=V/(1/k1+1/k2)
    np.testing.assert_allclose(a["D_x_C_m2"],D,rtol=1e-10,atol=1e-11)
    assert a["normalized_residual"]<=1e-10
    residual=np.diff(a["D_x_C_m2"],axis=0)/7+np.diff(a["D_y_C_m2"],axis=1)/n
    assert np.max(abs(residual))<1e-9*max(1,abs(D))
    np.testing.assert_allclose(a["E_interface_x_left_V_m"][n-1],D/k1,rtol=1e-10,atol=1e-11)
    np.testing.assert_allclose(a["E_interface_x_right_V_m"][n-1],D/k2,rtol=1e-10,atol=1e-11)

def test_gauge_shift_and_ideal_plates():
    a=electrostatic([1,1],[9,7],1,0,bc(123,123,True))
    assert np.all(a["phi_V"]==123) and np.all(a["D_x_C_m2"]==0)
    b=electrostatic([1,1],[9,7],1,0,bc(1,0,True))
    c=electrostatic([1,1],[9,7],1,0,bc(1e6+1,1e6,True))
    np.testing.assert_equal(b["D_x_C_m2"],c["D_x_C_m2"])
    d=parallel_plates(2,.5,3,eps=1)
    assert d["capacitance_F"]==6 and d["energy_J"]==12
    a=potential_gradient(lambda p:coulomb(p,[[0,0,0]],[1],eps=1),[[1,0,0]],1e-5)
    np.testing.assert_allclose(a["E_V_m"],[[1/(4*np.pi),0,0]],rtol=1e-9)

def test_native_wave_loss_and_source():
    n=20
    a=yee1d(1,n,40,eps=2,mu=1,sigma=np.linspace(.1,1,n),dt=.02,E0=2)
    assert np.all(a["joule_density_J_m3"]>=0)
    assert np.sum(a["joule_density_J_m3"])/n==pytest.approx(a["joule_J_m2"][-1],rel=1e-12)
    assert np.max(abs(a["closure_J_m2"]))<1e-10
    def j(t):
        result=np.zeros((13,9));result[4,3]=2*np.exp(-((t-.05)/.02)**2);return result
    b=tmz2d([1,2],[12,8],60,stride=3,eps=1,mu_x=1,mu_y=1,sigma=.4,current=j,dt=.03)
    assert np.all(b["joule_density_J_m3"]>=0)
    assert np.sum(b["joule_density_J_m3"])/12*2/8==pytest.approx(b["joule_J_m"][-1],rel=1e-12)
    assert np.max(abs(b["closure_J_m"]))<1e-10
    assert np.max(b["max_div_B_T_m"])<1e-10

def test_transpose_scalar():
    rng=np.random.default_rng(42);k=rng.uniform(1,4,(11,8));rho=rng.normal(size=k.shape)
    b=bc()
    a=electrostatic([2,1],[11,8],k,rho,b)
    c=electrostatic([1,2],[8,11],k.T,rho.T,b)
    np.testing.assert_allclose(a["phi_V"],c["phi_V"].T,atol=1e-13)
    np.testing.assert_allclose(a["D_x_C_m2"],c["D_y_C_m2"].T,atol=1e-12)

def test_exchange_three_kinds(tmp_path):
    e=solve(example("layered-capacitor"),tmp_path)
    w=solve(example("conductive-decay"),tmp_path)
    for packet in [exchange(e,"capacitance_per_length"),exchange(w,"joule_heat_density"),
                   exchange(w,"wave_probe",field="E_y_V_m",index=[2]),exchange(e,"scholar_evidence")]:
        p=save_exchange(packet,tmp_path/(packet["kind"]+".json"));assert load_exchange(p)==packet
        bad=copy.deepcopy(packet);bad["payload"]["unit"]="wrong"
        with pytest.raises(DomainError):validate_exchange(bad)
        bad["sha256"]=digest(canonical({k:v for k,v in bad.items() if k!="sha256"}))
        with pytest.raises(DomainError):validate_exchange(bad)

def test_manifest_tamper_metadata(tmp_path):
    r=solve(example("uniform-field"),tmp_path)
    m=read_json(r.path);m["fields"]["phi_V"]["unit"]="T";atomic_json(r.path,m)
    with pytest.raises(DomainError):load_run(r.path)
