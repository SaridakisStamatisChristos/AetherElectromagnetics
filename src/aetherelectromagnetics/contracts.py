"""Portable schemas from the live typed contract, not duplicate hand-maintained project definitions."""
from typing import Annotated,Literal,Any
from uuid import UUID
from pathlib import Path
from pydantic import BaseModel,ConfigDict,Field,ValidationError,TypeAdapter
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
class RunRecordV3(RunRecord):
    metadata_version:Literal[3]
class ExchangeBase(Record):
    schema:Literal["aether-em-exchange-v1"]
    run_id:UUID
    run_manifest_sha256:Hash
    project_id:UUID
    fingerprint:Hash
    sha256:Hash
class CapacitancePayload(Record):
    unit:Literal["F/m"]
    value:Annotated[float,Field(ge=0)]
    invariant_axis:Literal["z"]
    source:str
class HeatPayload(Record):
    unit:Literal["J/m^3"]
    values:list[float]|list[list[float]]
    shape:list[Nat]
    x_m:list[float]
    y_m:list[float]|None
    time_s:tuple[float,float]
    quadrature:str
    native:Literal["electric nodes"]
class ProbePayload(Record):
    unit:Literal["V/m","A/m"]
    field:Literal["E_y_V_m","E_z_V_m","H_z_A_m","H_x_A_m","H_y_A_m"]
    index:list[Nat]
    coordinates_m:list[float]
    time_s:list[float]
    values:list[float]
    native_offsets:dict[str,str]
class ScholarPayload(Record):
    unit:Literal["1"]
    title:str
    model:str
    status:Literal["OK"]
    constant_set:str
    artifacts:dict[str,Hash]
    diagnostics:dict[str,Any]
    provenance:dict[str,Any]
class ExperimentPayload(Record):
    unit:Literal["1"]
    project:Project
    semantic_sha256:Hash
    environment:dict[str,str]
class NativePayload(Record):
    metadata_version:Literal[2,3]
    environment:dict[str,str]
    semantic_sha256:Hash
    unit:str
    field:str
    project:Project
    fields:dict[str,FieldRecord]
    values:dict[str,Any]
class CapacitancePacket(ExchangeBase):
    kind:Literal["capacitance_per_length"]
    payload:CapacitancePayload
class HeatPacket(ExchangeBase):
    kind:Literal["joule_heat_density"]
    payload:HeatPayload
class ProbePacket(ExchangeBase):
    kind:Literal["wave_probe"]
    payload:ProbePayload
class ScholarPacket(ExchangeBase):
    kind:Literal["scholar_evidence"]
    payload:ScholarPayload
class ExperimentPacket(ExchangeBase):
    kind:Literal["experiment"]
    payload:ExperimentPayload
class NativePacket(ExchangeBase):
    kind:Literal["native_field"]
    payload:NativePayload
ExchangeRecord=TypeAdapter(Annotated[CapacitancePacket|HeatPacket|ProbePacket|ScholarPacket|ExperimentPacket|NativePacket,Field(discriminator="kind")])

def validate_run_record(data):
    try:return (RunRecordV3 if data.get("metadata_version")==3 else RunRecord).model_validate(data)
    except ValidationError as e:raise DomainError("invalid run v2 structural contract") from e

def validate_exchange_record(data):
    try:return ExchangeRecord.validate_python(data)
    except ValidationError as e:raise DomainError("invalid exchange envelope") from e

SCHEMAS={"project-v1":Project,"run-v2":RunRecord,"field-v2":FieldRecord,"run-v3":RunRecordV3,"field-v3":FieldRecord,"exchange-v1":ExchangeRecord}
def schema(name):
    if name not in SCHEMAS:raise DomainError("unknown schema")
    return {"$schema":"https://json-schema.org/draft/2020-12/schema",**(SCHEMAS[name].json_schema() if name=="exchange-v1" else SCHEMAS[name].model_json_schema())}
def write_schemas(directory):
    from .workspace import atomic_json
    d=Path(directory);d.mkdir(parents=True,exist_ok=True)
    for name in SCHEMAS:
        if (d/(name+".json")).exists():raise DomainError("schema output exists")
    for name in SCHEMAS:atomic_json(d/(name+".json"),schema(name))
    return [str(d/(name+".json")) for name in SCHEMAS]
