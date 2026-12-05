"""Packaged editable experiments; each instance has an independent project identity."""
from importlib.resources import files
import json
from uuid import uuid4
from .models import Project
from .validation import DomainError

def list_examples():
    return sorted(p.name[:-5] for p in files("aetherelectromagnetics").joinpath("examples").iterdir() if p.name.endswith(".json"))

def example(name):
    if name not in list_examples():raise DomainError("unknown example")
    data=json.loads(files("aetherelectromagnetics").joinpath("examples",name+".json").read_text(encoding="utf-8"))
    data["project_id"]=str(uuid4())
    return Project.model_validate(data)

def additional_examples():
    """Additional editable models; the canonical fourteen remain stable."""
    return ("ideal-plates","uniform-magnetic-field")
def additional_example(name):
    if name=="ideal-plates":
        model={"kind":"ideal_plates","voltage_V":10.,"separation_m":.02,"area_m2":.01,"eps_r":1.}
    elif name=="uniform-magnetic-field":
        model={"kind":"uniform_b","field_T":[0.,.001,0.]}
    else:raise DomainError("unknown additional example")
    return Project.model_validate({"title":name.replace("-"," ").title(),"model":model,"provenance":{"kind":"synthetic_analytic_fixture","license":"CC0-1.0"}})
