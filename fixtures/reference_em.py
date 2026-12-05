"""Independent specification fixtures; not application tests."""
import math
import numpy as np
import scipy
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve
from numpy.testing import assert_allclose as close
passed=[]
def check(id, label, fn):
    fn(); passed.append(id); print(f'{id} PASS {label}')
def require(c):
    if not c: raise AssertionError('condition failed')
# Dimensionless manufactured fixtures use eps=mu=c=1 unless stated.
def field(q, r):
    r=np.asarray(r,float); d=np.linalg.norm(r); return q/(4*np.pi*d),q*r/(4*np.pi*d**3)
def f01():
    p,e=field(4*np.pi,[2,0,0]);close(p,.5);close(e,[.25,0,0]);
def f02():
    p,e=field(1,[1,2,3]);p2,e2=field(-1,[1,2,3]);close(p+p2,0);close(e+e2,0)
def f03():
    x=np.array([.3,.4,.7]);E=np.array([2.,-3.,4.]);h=1e-5;grad=np.array([(-E@(x+h*v)+E@(x-h*v))/(2*h) for v in np.eye(3)]);close(-grad,E,rtol=1e-9)
def f04():
    # axial dipole exact q=1,d=1, far reference 1/(4pi r^2)
    r=np.array([5.,10.,20.]);p=(1/(r-.5)-1/(r+.5))/(4*np.pi);err=abs(p*4*np.pi*r*r-1);require(np.all(np.diff(err)<0))
def f05():
    # exact radial D and midpoint solid-angle quadrature on sphere
    n=256; th=(np.arange(n)+.5)*np.pi/n; flux=(2*np.pi)*(np.pi/n)*np.sin(th).sum()/(4*np.pi);close(flux,1,rtol=1e-5)
# Independent FV assembler with prescribed cell densities; dimensionless unit square.
def fv(n, k=None, rho=None, left=0., right=0., sides='dirichlet'):
    h=1/n; k=np.ones((n,n)) if k is None else k; rho=np.zeros((n,n)) if rho is None else rho
    M=lil_matrix((n*n,n*n)); b=(rho*h*h).ravel().copy()
    for i in range(n):
        for j in range(n):
            a=i*n+j
            for di,dj in [(1,0),(-1,0),(0,1),(0,-1)]:
                ii,jj=i+di,j+dj
                if 0<=ii<n and 0<=jj<n:
                    g=2/(1/k[i,j]+1/k[ii,jj]);M[a,a]+=g;M[a,ii*n+jj]-=g
                elif di or sides=='dirichlet':
                    g=2*k[i,j];M[a,a]+=g;b[a]+=g*(left if ii<0 else right if ii>=n else 0)
    M=M.tocsr();u=spsolve(M,b);return u.reshape(n,n), M,b

def manufactured(n):
    x=(np.arange(n)+.5)/n;u=np.sin(np.pi*x[:,None])*np.sin(np.pi*x[None,:]);v,M,b=fv(n,rho=2*np.pi**2*u);return np.sqrt(np.mean((v-u)**2)),v,M,b

def f06():
    e,_,_,_=manufactured(16);require(e<.005)
def f07():
    errs=[manufactured(n)[0] for n in (16,32,64)];orders=np.log2(np.array(errs[:-1])/errs[1:]);require(min(orders)>1.8);print('  FV errors',errs,'orders',orders.tolist())
def f08():
    _,u,M,b=manufactured(16);close((M-M.T).data,0,atol=1e-14);require(np.max(abs(M@u.ravel()-b))<1e-12);require(np.max(M.data[M.data<0])<0)
def layered():
    n=16;k=np.ones((n,n));k[n//2:]=4.;u,_,_=fv(n,k=k,left=1,right=0,sides='neumann');h=1/n;return u,k,h

def f09():
    u,k,h=layered();D=2*(1-u[0,:])/h;close(D,1.6,rtol=1e-12);g=2/(1/k[:-1]+1/k[1:]);close(g*(u[:-1]-u[1:])/h,1.6,rtol=1e-12)
def f10():
    u,k,h=layered();left=(2*k[0]*(1-u[0])).sum();right=(2*k[-1]*u[-1]).sum();close(left,right);close(left,1.6);U=.5*left;close(U,.8)
def f11():
    mu=2.;I=3.;b=lambda r:mu*I/(2*np.pi*r);close(b(1)/b(2),2);close(b(1)*2*np.pi/mu,I)
def f12():
    v=np.array([1.,2.,3.]);b=np.array([-4.,5.,6.]);F=2*np.cross(v,b);close([v@F,b@F],0,atol=1e-13)
def loop(n,z):
    a=2*np.pi*np.arange(n+1)/n;p=np.stack([np.cos(a),np.sin(a),np.zeros_like(a)],axis=1);dl=np.diff(p,axis=0);r=np.array([0,0,z])-(p[1:]+p[:-1])/2;return np.sum(np.cross(dl,r)/np.linalg.norm(r,axis=1)[:,None]**3,axis=0)/(4*np.pi)
def f13():
    z=.7;target=.5/(1+z*z)**1.5;err=[abs(loop(n,z)[2]-target) for n in [32,64,128,256]];require(min(np.log2(np.array(err[:-1])/err[1:]))>1.8);close(loop(256,z)[:2],0,atol=1e-15);print('  loop errors',err)
def f14():
    z=np.array([5.,10.,20.]);exact=.5/(1+z*z)**1.5;far=.5/z**3;require(np.all(np.diff(abs(exact/far-1))<0))
def f15():
    errs=[manufactured(n)[0] for n in (16,32,64)];require(min(np.log2(np.array(errs[:-1])/errs[1:]))>1.8)
def f16():
    rng=np.random.default_rng(42);a=rng.normal(size=(11,9));bx=np.diff(a,axis=1);by=-np.diff(a,axis=0);close(np.diff(bx,axis=0)+np.diff(by,axis=1),0,atol=2e-15);close(np.diff(a+3,axis=0),np.diff(a,axis=0),atol=2e-15)
def f17():
    n=100;I=2.;r=.7;mu=3.;H=I/(2*np.pi*r);close(np.sum(np.full(n,H*2*np.pi*r/n)),I);require(.5*mu*H**2>0)
def f18():
    k=np.array([0.,0.,1.]);E=np.array([2.,-3.,0.]);Z=5.;H=np.cross(k,E)/Z;close(E@k,0);close(H@k,0);close(np.linalg.norm(E)/np.linalg.norm(H),Z);close(np.cross(E,H),k*(E@E)/Z)
def f19():
    rng=np.random.default_rng(0)
    for a,b in rng.uniform(.1,10,(40,2)):
        r=(b-a)/(a+b);t=2*b/(a+b);close(r*r+a/b*t*t,1,rtol=1e-14)
def f20():
    # Ehat=(1,i,0) under exp(-iwt) traces x to +y
    E=np.array([1,1j,0]);close(np.real(E*np.exp(-1j*np.pi/2)),[0,1,0],atol=1e-15)
def periodic(n=64,S=.6,steps=100):
    dx=1/n;dt=S*dx;k=2*np.pi;w=2/dt*np.arcsin(S*np.sin(k*dx/2));x=np.arange(n)*dx;xh=x+dx/2;e=np.cos(k*x);hm=np.cos(k*xh+w*dt/2);energy=[]
    for j in range(steps):
        hp=hm-S*(np.roll(e,-1)-e);energy.append(.5*dx*(e@e+hm@hp));e=e-S*(hp-np.roll(hp,1));hm=hp
    return e,np.cos(k*x-w*steps*dt),np.array(energy),w

def f21():
    a,b,_,_=periodic();close(a,b,atol=1e-13)
def f22():
    _,_,en,_=periodic();require(np.ptp(en)/en[0]<1e-13)
def f23():
    ws=np.array([periodic(n)[3] for n in (32,64,128)]);err=abs(ws-2*np.pi);require(min(np.log2(err[:-1]/err[1:]))>1.8);print('  wave phase errors',err.tolist())
def f24():
    eps=2.;sigma=.8;dt=.1;a=(eps-sigma*dt/2)/(eps+sigma*dt/2);E=3.;q=0
    for n in range(40):
        new=a*E;q+=sigma*dt*((new+E)/2)**2;E=new
    close(E,3*a**40);close(q,.5*eps*(9-E**2));require(q>=0)
def f25():
    e=0.;dt=.1;eps=2.;J=3.;work=0
    for n in range(10):
        new=e-dt*J/eps;work-=dt*J*(e+new)/2;e=new
    close(.5*eps*e*e,work)
def tmz(nx=24,ny=18,steps=100):
    dx=1/nx;dy=2/ny;dt=.6/np.sqrt(dx**-2+dy**-2);kx=np.pi;ky=np.pi/2;w=2/dt*np.arcsin(dt*np.sqrt((np.sin(kx*dx/2)/dx)**2+(np.sin(ky*dy/2)/dy)**2));x=np.arange(nx+1)*dx;y=np.arange(ny+1)*dy;e=np.sin(kx*x[:,None])*np.sin(ky*y[None,:]);e[[0,-1],:]=0;e[:,[0,-1]]=0;mode=e.copy();hx=.5*dt*np.diff(e,axis=1)/dy;hy=-.5*dt*np.diff(e,axis=0)/dx;energy=[]
    for j in range(steps):
        hp_x=hx-dt*np.diff(e,axis=1)/dy;hp_y=hy+dt*np.diff(e,axis=0)/dx;energy.append(.5*dx*dy*(np.sum(e*e)+np.sum(hx*hp_x)+np.sum(hy*hp_y)));new=e.copy();new[1:-1,1:-1]+=dt*(np.diff(hp_y,axis=0)[:,1:-1]/dx-np.diff(hp_x,axis=1)[1:-1,:]/dy);e,hx,hy=new,hp_x,hp_y
    div=np.diff(hx,axis=0)/dx+np.diff(hy,axis=1)/dy
    return e,mode*np.cos(w*steps*dt),np.array(energy),div

def f26():
    e,ref,_,_=tmz();close(e,ref,atol=2e-13);require(np.all(e[[0,-1],:]==0))
def f27():
    _,_,u,div=tmz();require(np.ptp(u)/u[0]<1e-12);close(div,0,atol=2e-12)
def f28():
    dx=dy=1.;dt=.9;require(dt/dx<1 and dt*np.sqrt(dx**-2+dy**-2)>1)
for i,(label,fn) in enumerate([(x.__name__,x) for x in [f01,f02,f03,f04,f05,f06,f07,f08,f09,f10,f11,f12,f13,f14,f15,f16,f17,f18,f19,f20,f21,f22,f23,f24,f25,f26,f27,f28]],1):check(f'F{i:02}',label,fn)
print(f'{len(passed)}/28 groups passed; NumPy {np.__version__}; SciPy {scipy.__version__}')
