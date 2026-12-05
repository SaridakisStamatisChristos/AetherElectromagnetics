"""Bounded publication options; presentation never changes frozen scientific data."""
from typing import Annotated,Literal
from pydantic import Field,model_validator
from .models import Frozen,Real

class Publication(Frozen):
    layout:Literal["side-by-side","stacked","field-only","scientific-plate"]="side-by-side"
    annotation:str=Field(default="",max_length=500)
    diagnostic:str|None=None
    probe_m:tuple[Real,Real]|None=None
    contours:bool=True
    arrows:bool=True
    geometry:bool=True

    @model_validator(mode="after")
    def compatible(self):
        if self.layout=="field-only" and self.diagnostic is not None:raise ValueError("field-only layout has no diagnostic panel")
        if self.diagnostic=="probe" and self.probe_m is None:raise ValueError("probe history requires coordinates")
        return self
