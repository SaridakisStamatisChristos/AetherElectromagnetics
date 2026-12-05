"""Versioned frozen SI project contracts. No executable expressions."""
from typing import Annotated,Literal
from uuid import UUID,uuid4
from pydantic import BaseModel,ConfigDict,Field,model_validator
import numpy as np
from .constants import EPS0,MU0,CONSTANT_SET
from .validation import DomainError

Positive=Annotated[float,Field(strict=True,gt=0,le=1e12)]
Nonnegative=Annotated[float,Field(strict=True,ge=0,le=1e12)]
Real=Annotated[float,Field(strict=True,allow_inf_nan=False)]
Count=Annotated[int,Field(strict=True,ge=2,le=2048)]
Vec3=tuple[Real,Real,Real]
Side=Literal["xmin","xmax","ymin","ymax"]

class Frozen(BaseModel):
    model_config=ConfigDict(extra="forbid",frozen=True,allow_inf_nan=False,revalidate_instances="always")
class Material(Frozen):
    id:str=Field(min_length=1,max_length=64)
    eps_r:Positive=1.
    mu_r:Positive=1.
    sigma_S_m:Nonnegative=0.
    unit_convention:Literal["relative_eps_mu_absolute_sigma_S_m"]="relative_eps_mu_absolute_sigma_S_m"
    source:str|None=None
    validity:Literal["linear_isotropic_nondispersive"]="linear_isotropic_nondispersive"
class Coordinates(Frozen):
    frame:Literal["cartesian_xy"]="cartesian_xy"
    unit:Literal["m"]="m"
    invariant_axis:Literal["z"]="z"
class Domain(Frozen):
    origin_m:tuple[Real,Real]=(0.,0.)
    length_m:tuple[Positive,Positive]
    cells:tuple[Count,Count]
class Region(Frozen):
    id:str
    kind:Literal["rectangle"]="rectangle"
    bounds_m:tuple[Real,Real,Real,Real]
    material_id:str
    @model_validator(mode="after")
    def rectangle(self):
        x,y,X,Y=self.bounds_m
        if not (x<X and y<Y): raise ValueError("nonpositive region")
        return self
class Source(Frozen):
    id:str
    kind:Literal["uniform","rectangle","manufactured_sine"]="uniform"
    value:Real
    unit:Literal["C/m^3","A/m^2"]
    bounds_m:tuple[Real,Real,Real,Real]|None=None
    @model_validator(mode="after")
    def bounds(self):
        if (self.kind=="rectangle")!=(self.bounds_m is not None):raise ValueError("rectangle bounds required only for rectangle")
        if self.bounds_m:
            x,y,X,Y=self.bounds_m
            if not (x<X and y<Y):raise ValueError("invalid source rectangle")
        return self
class PotentialBC(Frozen):
    kind:Literal["potential"]
    value_V:Real
    label:str|None=None
class DBC(Frozen):
    kind:Literal["normal_D"]
    value_C_m2:Real
    label:str|None=None
class AzBC(Frozen):
    kind:Literal["vector_potential"]
    value_T_m:Real
    label:str|None=None
class HBC(Frozen):
    kind:Literal["normal_reluctivity_flux"]
    value_A_m:Real
    label:str|None=None
Boundary=Annotated[PotentialBC|DBC|AzBC|HBC,Field(discriminator="kind")]

def aligned(bounds,domain):
    lo=np.array(domain.origin_m);h=np.array(domain.length_m)/domain.cells
    p=(np.asarray(bounds).reshape(2,2)-lo)/h
    rounded=np.rint(p)
    if not np.all(np.isfinite(p)) or np.max(abs(p-rounded))>1e-8 or np.any(rounded[0]<0) or np.any(rounded[1]>domain.cells) or np.any(rounded[1]<=rounded[0]):
        raise ValueError("region not aligned to realized grid")
    return tuple(int(v) for v in rounded.ravel())

class ScalarModel(Frozen):
    kind:Literal["electrostatic_fv2d","magnetostatic_az2d"]
    coordinates:Coordinates=Coordinates()
    domain:Domain
    materials:tuple[Material,...]=(Material(id="vacuum"),)
    background_material:str="vacuum"
    regions:tuple[Region,...]=()
    sources:tuple[Source,...]=()
    boundaries:dict[Side,Boundary]
    gauge:tuple[Annotated[int,Field(strict=True)],Annotated[int,Field(strict=True)]]=(0,0)
    @model_validator(mode="after")
    def physical(self):
        if np.prod(self.domain.cells)>160000:raise ValueError("direct sparse reference cell budget")
        ids=[m.id for m in self.materials]
        if len(set(ids))!=len(ids) or self.background_material not in ids:raise ValueError("invalid material IDs")
        if any(m.sigma_S_m!=0 for m in self.materials):raise ValueError("conductivity not supported in static scalar model")
        boxes=[]
        for r in self.regions:
            if r.material_id not in ids:raise ValueError("unknown material")
            x,y,X,Y=aligned(r.bounds_m,self.domain)
            if any(max(x,a)<min(X,c) and max(y,b)<min(Y,d) for a,b,c,d in boxes):raise ValueError("overlapping material regions")
            boxes.append((x,y,X,Y))
        if len({r.id for r in self.regions})!=len(self.regions) or len({s.id for s in self.sources})!=len(self.sources):raise ValueError("duplicate IDs")
        electric=self.kind=="electrostatic_fv2d"
        for s in self.sources:
            if s.unit!=("C/m^3" if electric else "A/m^2"):raise ValueError("source unit incompatible with model")
            if s.bounds_m:aligned(s.bounds_m,self.domain)
        if set(self.boundaries)!={"xmin","xmax","ymin","ymax"}:raise ValueError("all four faces required")
        if any(b.kind not in (("potential","normal_D") if electric else ("vector_potential","normal_reluctivity_flux")) for b in self.boundaries.values()):raise ValueError("wrong boundary units/model")
        labels={}
        for side,b in self.boundaries.items():
            if b.kind in ("potential","vector_potential"):
                value=b.value_V if b.kind=="potential" else b.value_T_m
                label=b.label or side
                if label in labels and labels[label]!=value:raise ValueError("contradictory electrode boundary values")
                labels[label]=value
        if any(not 0<=g<n for g,n in zip(self.gauge,self.domain.cells)):raise ValueError("gauge outside grid")
        if all(b.kind in ("normal_D","normal_reluctivity_flux") for b in self.boundaries.values()):
            # Exact native cell sum for each admitted source, no sparse allocation.
            nx,ny=self.domain.cells;lx,ly=self.domain.length_m;area=(lx/nx)*(ly/ny)
            total=absolute=0.
            for s in self.sources:
                if s.kind=="uniform":weight=nx*ny
                elif s.kind=="rectangle":
                    i,j,I,J=aligned(s.bounds_m,self.domain);weight=(I-i)*(J-j)
                else:weight=float(np.sin(np.pi*(np.arange(nx)+.5)/nx).sum()*np.sin(np.pi*(np.arange(ny)+.5)/ny).sum())
                value=s.value*weight*area;total+=value;absolute+=abs(value)
            flux=[]
            for side,b in self.boundaries.items():
                value=b.value_C_m2 if electric else b.value_A_m
                flux.append(value*(ly if side.startswith("x") else lx))
            scale=max(absolute,sum(map(abs,flux)),1e-300)
            if not np.isfinite([total,scale,*flux]).all() or abs(total-sum(flux))>1e-12*scale:raise ValueError("incompatible pure Neumann net source/flux")
        return self

class SampleGrid(Frozen):
    x_m:tuple[Real,Real]=(-1.,1.)
    y_m:tuple[Real,Real]=(-1.,1.)
    z_m:Real=0.
    samples:tuple[Count,Count]=(64,64)
    @model_validator(mode="after")
    def grid(self):
        if self.x_m[0]>=self.x_m[1] or self.y_m[0]>=self.y_m[1] or np.prod(self.samples)>200000:raise ValueError("invalid analytic sample grid")
        return self
class Charge(Frozen):
    id:str
    position_m:Vec3
    charge_C:Real
class FluxSphere(Frozen):
    center_m:Vec3
    radius_m:Positive
    orders:tuple[Annotated[int,Field(strict=True,ge=4,le=256)],...]=(8,16,32,64)
    @model_validator(mode="after")
    def check(self):
        if not 1<=len(self.orders)<=8 or self.orders!=tuple(sorted(set(self.orders))):raise ValueError("increasing quadrature orders required")
        return self
class FieldLines(Frozen):
    seeds_m:tuple[Vec3,...]=Field(min_length=1,max_length=128)
    bounds_m:tuple[Vec3,Vec3]
    step_m:Positive
    steps:Annotated[int,Field(strict=True,ge=1,le=10000)]=500
    min_field:Nonnegative=0.
    @model_validator(mode="after")
    def check(self):
        if any(a>=b for a,b in zip(*self.bounds_m)) or self.steps*len(self.seeds_m)>100000:raise ValueError("field-line bounds or budget")
        return self
class CoulombModel(Frozen):
    kind:Literal["coulomb"]="coulomb"
    grid:SampleGrid=SampleGrid()
    sources:tuple[Charge,...]=Field(min_length=1,max_length=4096)
    eps_r:Positive=1.
    exclusion_m:Nonnegative=0.
    flux_sphere:FluxSphere|None=None
    field_lines:FieldLines|None=None
    @model_validator(mode="after")
    def unique(self):
        if len({q.id for q in self.sources})!=len(self.sources):raise ValueError("duplicate charges")
        return self
class UniformEModel(Frozen):
    kind:Literal["uniform_e"]="uniform_e"
    grid:SampleGrid=SampleGrid()
    field_V_m:Vec3
    reference_m:Vec3=(0,0,0)
    reference_V:Real=0.
    eps_r:Positive=1.
    field_lines:FieldLines|None=None
class PlatesModel(Frozen):
    kind:Literal["ideal_plates"]="ideal_plates"
    grid:SampleGrid=SampleGrid(x_m=(0.,.02),y_m=(-.02,.02))
    voltage_V:Real=10.
    separation_m:Positive=.02
    area_m2:Positive=.01
    eps_r:Positive=1.
    @model_validator(mode="after")
    def gap(self):
        if self.grid.x_m[1]<=0 or self.grid.x_m[0]>=self.separation_m:raise ValueError("sample grid must intersect ideal plate gap")
        return self
class WireModel(Frozen):
    kind:Literal["wire"]="wire"
    grid:SampleGrid=SampleGrid()
    current_A:Real
    origin_m:Vec3=(0,0,0)
    axis:Vec3=(0,0,1)
    mu_r:Positive=1.
    exclusion_m:Nonnegative=0.
    @model_validator(mode="after")
    def axis_valid(self):
        if not any(self.axis):raise ValueError("wire axis must be nonzero")
        return self
class LoopModel(Frozen):
    kind:Literal["loop"]="loop"
    grid:SampleGrid=SampleGrid()
    current_A:Real
    radius_m:Positive
    origin_m:Vec3=(0,0,0)
    axis:Vec3=(0,0,1)
    mu_r:Positive=1.
    exclusion_m:Nonnegative=0.
    segments:Annotated[int,Field(strict=True,ge=8,le=4096)]=128
    @model_validator(mode="after")
    def axis_valid(self):
        if not any(self.axis):raise ValueError("loop axis must be nonzero")
        return self
class UniformBModel(Frozen):
    kind:Literal["uniform_b"]="uniform_b"
    grid:SampleGrid=SampleGrid()
    field_T:Vec3
    mu_r:Positive=1.
class PlaneModel(Frozen):
    kind:Literal["plane_wave"]="plane_wave"
    grid:SampleGrid=SampleGrid()
    frequency_Hz:Positive
    time_s:Real=0.
    direction:Vec3=(1,0,0)
    polarization_real:tuple[Real,Real]=(1,0)
    polarization_imag:tuple[Real,Real]=(0,0)
    eps_r:Positive=1.
    mu_r:Positive=1.
    standing:bool=False
    @model_validator(mode="after")
    def direction_valid(self):
        if not any(self.direction):raise ValueError("wave direction must be nonzero")
        return self
class InterfaceModel(Frozen):
    kind:Literal["interface"]="interface"
    eps_r1:Positive=1.
    mu_r1:Positive=1.
    eps_r2:Positive=4.
    mu_r2:Positive=1.
    pec:bool=False
    frequency_Hz:Positive=1e9
    amplitude_V_m:Real=1.
    length_m:Positive=1.
    time_s:Real=0.
    samples:Annotated[int,Field(strict=True,ge=2,le=2048)]=256
class Pulse(Frozen):
    index:tuple[Annotated[int,Field(strict=True)],...]
    amplitude_A_m2:Real
    center_s:Nonnegative
    width_s:Positive
class WaveBase(Frozen):
    steps:Annotated[int,Field(strict=True,ge=1,le=20000)]=100
    stride:Annotated[int,Field(strict=True,ge=1)]=5
    dt_s:Positive|None=None
    safety:Annotated[float,Field(gt=0,le=1)]=.95
    material:Material=Material(id="vacuum")
    current:Pulse|None=None
    @model_validator(mode="after")
    def frames(self):
        if self.stride>self.steps or 1+(self.steps+self.stride-1)//self.stride>200:raise ValueError("frame budget")
        return self
def wave_budget(length,intervals,steps,stride,materials,safety,dt,dimensions):
    h=np.array(length,dtype=float)/intervals
    if not np.all(np.isfinite(h)) or np.any(h<=0):raise ValueError("invalid wave spacing")
    frames=1+(steps+stride-1)//stride
    if np.prod(np.array(intervals)+1)*8*(frames*(3 if dimensions==2 else 2)+30)>256*1024**2:
        raise ValueError("wave array budget")
    v=1/np.sqrt(EPS0*min(m.eps_r for m in materials)*MU0*min(m.mu_r for m in materials))
    limit=1/(v*np.sqrt(np.sum(1/h**2)))
    if not np.isfinite(limit) or limit<=0 or dt is not None and dt>safety*limit*(1+4*np.finfo(float).eps):
        raise ValueError("CFL timestep exceeds conservative bound")
class Layer1D(Frozen):
    id:str
    bounds_m:tuple[Real,Real]
    material_id:str
class Wave1D(WaveBase):
    kind:Literal["yee1d"]="yee1d"
    length_m:Positive
    intervals:Annotated[int,Field(strict=True,ge=2,le=65536)]
    boundary:Literal["periodic","pec"]="periodic"
    mode:Annotated[int,Field(strict=True,ge=1)]|None=None
    initial_E_V_m:Real=0.
    materials:tuple[Material,...]=()
    regions:tuple[Layer1D,...]=()
    @model_validator(mode="after")
    def check(self):
        if self.boundary=="pec" and self.initial_E_V_m!=0:raise ValueError("PEC uniform initial E must be zero")
        if self.mode and (self.mode>(self.intervals-1 if self.boundary=="pec" else (self.intervals-1)//2) or self.material.sigma_S_m or self.regions):raise ValueError("invalid lossless mode")
        ids=[self.material.id]+[m.id for m in self.materials]
        if len(set(ids))!=len(ids):raise ValueError("duplicate material")
        if len({r.id for r in self.regions})!=len(self.regions):raise ValueError("duplicate material region")
        boxes=[]
        for r in self.regions:
            if r.material_id not in ids:raise ValueError("unknown material")
            a,b=np.array(r.bounds_m)/self.length_m*self.intervals
            if not (0<=a<b<=self.intervals) or max(abs(a-round(a)),abs(b-round(b)))>1e-8:raise ValueError("unaligned 1D layer")
            if any(max(a,x)<min(b,y) for x,y in boxes):raise ValueError("overlapping layers")
            boxes.append((a,b))
        wave_budget([self.length_m],[self.intervals],self.steps,self.stride,[self.material,*self.materials],self.safety,self.dt_s,1)
        if self.current:
            i=self.current.index
            if len(i)!=1 or not (0<=i[0]<self.intervals) or self.boundary=="pec" and i[0]==0:raise ValueError("source index not in active E support")
        return self
class Wave2D(WaveBase):
    kind:Literal["tmz2d"]="tmz2d"
    length_m:tuple[Positive,Positive]
    intervals:tuple[Annotated[int,Field(strict=True,ge=2,le=512)],Annotated[int,Field(strict=True,ge=2,le=512)]]
    materials:tuple[Material,...]=()
    regions:tuple[Region,...]=()
    mode:tuple[Annotated[int,Field(strict=True)],Annotated[int,Field(strict=True)]]|None=None
    @model_validator(mode="after")
    def check(self):
        if self.mode and (self.material.sigma_S_m or self.regions or any(not 1<=m<n for m,n in zip(self.mode,self.intervals))):raise ValueError("invalid homogeneous lossless cavity mode")
        if self.current and (len(self.current.index)!=2 or any(not 0<i<n for i,n in zip(self.current.index,self.intervals))):raise ValueError("source must be interior E node")
        ids=[self.material.id]+[m.id for m in self.materials]
        if len(set(ids))!=len(ids):raise ValueError("duplicate material")
        if len({r.id for r in self.regions})!=len(self.regions):raise ValueError("duplicate material region")
        domain=Domain(length_m=self.length_m,cells=self.intervals)
        boxes=[]
        for r in self.regions:
            if r.material_id not in ids:raise ValueError("unknown material")
            x,y,X,Y=aligned(r.bounds_m,domain)
            if any(max(x,a)<min(X,c) and max(y,b)<min(Y,d) for a,b,c,d in boxes):raise ValueError("overlap")
            boxes.append((x,y,X,Y))
        wave_budget(self.length_m,self.intervals,self.steps,self.stride,[self.material,*self.materials],self.safety,self.dt_s,2)
        return self

Model=Annotated[ScalarModel|CoulombModel|UniformEModel|PlatesModel|WireModel|LoopModel|UniformBModel|PlaneModel|InterfaceModel|Wave1D|Wave2D,Field(discriminator="kind")]
class Solver(Frozen):
    method:Literal["auto","fv_direct","analytic","yee_reference","yee_numba"]="auto"
    dtype:Literal["float64"]="float64"
    constant_set:Literal["educational_mu0_v1"]=CONSTANT_SET
class Outputs(Frozen):
    fields:tuple[str,...]=()
    diagnostics:tuple[str,...]=()
class Provenance(Frozen):
    kind:str="user_experiment"
    license:str="unspecified"
    source:str|None=None
class View(Frozen):
    theme:Literal["scientific_light","scientific_dark","textbook_monochrome","presentation"]="scientific_light"
    show_materials:bool=True
class Timeline(Frozen):
    fps:Annotated[int,Field(strict=True,ge=1,le=60)]=30
    seconds:Annotated[float,Field(strict=True,gt=0,le=30)]=6.
    interpolation:Literal["hold_observed"]="hold_observed"
class Project(Frozen):
    schema_version:Literal[1]=1
    project_id:UUID=Field(default_factory=uuid4)
    revision:Annotated[int,Field(strict=True,ge=0)]=0
    title:str=Field(min_length=1,max_length=200)
    model:Model
    solver:Solver=Solver()
    outputs:Outputs=Outputs()
    provenance:Provenance=Provenance()
    view:View=View()
    timeline:Timeline=Timeline()
    @model_validator(mode="after")
    def solver_matches(self):
        kind=self.model.kind
        method="fv_direct" if kind in ("electrostatic_fv2d","magnetostatic_az2d") else "yee_reference" if kind in ("yee1d","tmz2d") else "analytic"
        allowed=("auto",method,"yee_numba") if method=="yee_reference" else ("auto",method)
        if self.solver.method not in allowed:raise ValueError("solver incompatible with model")
        return self

def validate_project(data):
    return Project.model_validate(data)
