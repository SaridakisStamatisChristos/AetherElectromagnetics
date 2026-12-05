"""Portable schemas from the live typed contract, not duplicate hand-maintained project definitions."""
from typing import Annotated,Literal,Any
from uuid import UUID
from pathlib import Path
from pydantic import BaseModel,ConfigDict,Field,ValidationError
from .models import Project
from .validation import DomainError

Hash=Annotated[str,Field(pattern=r"^[0-9a-f]{64}$")]
Nat=Annotated[int,Field(strict=True,ge=0)]
Status=Literal["OK","DOMAIN_ERROR","UNSUPPORTED","SINGULAR","NONCONVERGED","NUMERIC_FAILURE","RESOURCE_LIMIT","CANCELLED","PARTIAL"]

class Record(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
class FieldRecord(Record):
    shape:list[Nat]=Field(max_length=4)
    dtype:str
    axes:list[str]
    unit:str
    native_offsets:dict[str,str]
    coordinate_support:dict[str,str]
    mask:str|None
    compression:Literal["npz_deflate"]
    mask_policy:Literal["NaN only where explicit validity mask is false"]
class RunRecord(Record):
    schema_version:Literal[1]
    metadata_version:Literal[2]
    run_id:UUID
    project_id:UUID
    revision:Nat
    status:Status
    created_utc:str
    elapsed_s:Annotated[float,Field(ge=0)]
    fingerprint:Hash
    constant_set:Literal["educational_mu0_v1"]
    backend:str
    environment:dict[str,str]
    artifacts:dict[str,Hash]
    fields:dict[str,FieldRecord]
    semantic_input_sha256:Hash
    requested_model:dict[str,Any]
    provenance:dict[str,Any]
    diagnostics:dict[str,Any]
class ExchangeRecord(Record):
    schema:Literal["aether-em-exchange-v1"]
    kind:Literal["capacitance_per_length","joule_heat_density","wave_probe","scholar_evidence","native_field","experiment"]
    run_id:UUID
    run_manifest_sha256:Hash
    project_id:UUID
    fingerprint:Hash
    payload:dict[str,Any]
    sha256:Hash

def validate_run_record(data):
    try:return RunRecord.model_validate(data)
    except ValidationError as e:raise DomainError("invalid run v2 structural contract") from e

def validate_exchange_record(data):
    try:return ExchangeRecord.model_validate(data)
    except ValidationError as e:raise DomainError("invalid exchange envelope") from e

SCHEMAS={"project-v1":Project,"run-v2":RunRecord,"field-v2":FieldRecord,"exchange-v1":ExchangeRecord}
def schema(name):
    if name not in SCHEMAS:raise DomainError("unknown schema")
    return {"$schema":"https://json-schema.org/draft/2020-12/schema",**SCHEMAS[name].model_json_schema()}
def write_schemas(directory):
    from .workspace import atomic_json
    d=Path(directory);d.mkdir(parents=True,exist_ok=True)
    for name in SCHEMAS:
        if (d/(name+".json")).exists():raise DomainError("schema output exists")
    for name in SCHEMAS:atomic_json(d/(name+".json"),schema(name))
    return [str(d/(name+".json")) for name in SCHEMAS]
