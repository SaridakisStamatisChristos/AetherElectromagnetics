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
