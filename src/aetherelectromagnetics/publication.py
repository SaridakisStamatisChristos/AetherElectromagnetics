"""Bounded publication options; presentation never changes frozen scientific data."""
from typing import Annotated,Literal
from pydantic import Field
from .models import Frozen,Real

class Publication(Frozen):
    layout:Literal["side-by-side","stacked","field-only","scientific-plate"]="side-by-side"
    annotation:str=Field(default="",max_length=500)
    diagnostic:str|None=None
    probe_m:tuple[Real,Real]|None=None
    contours:bool=True
    arrows:bool=True
    geometry:bool=True
