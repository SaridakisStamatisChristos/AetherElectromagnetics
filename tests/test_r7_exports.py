import json
import numpy as np
import pytest
from aetherelectromagnetics import solve,export,read_export
from aetherelectromagnetics.gallery import example
from aetherelectromagnetics.workspace import atomic_json,file_hash
from aetherelectromagnetics.validation import DomainError

@pytest.mark.parametrize("kind",["npz","csv","json"])
@pytest.mark.parametrize("name",["charge-and-dipole","polarized-wave","layered-capacitor"])
def test_scientific_roundtrip(tmp_path,name,kind):
    r=solve(example(name),tmp_path)
    path=export(r,kind,tmp_path/("native."+kind))
    a,m=read_export(path)
    assert m["fields"]==r.manifest["fields"]
    for key,v in r.arrays.items():
        np.testing.assert_equal(a[key],v)
        assert a[key].dtype==v.dtype and not a[key].flags.writeable
    with pytest.raises(DomainError):export(r,kind,path)

def test_rehashed_csv_unit_tamper(tmp_path):
    r=solve(example("uniform-field"),tmp_path)
    p=export(r,"csv",tmp_path/"a.csv")
    lines=p.read_text().splitlines();row=lines[1].split(",");row[1]="wrong";lines[1]=",".join(row)
    p.write_text("\n".join(lines)+"\n")
    side=p.with_suffix(".csv.manifest.json");m=json.loads(side.read_text());m["data_sha256"]=file_hash(p);atomic_json(side,m)
    with pytest.raises(DomainError):read_export(p)

def test_partial_manifest_conflict(tmp_path):
    r=solve(example("uniform-field"),tmp_path)
    p=tmp_path/"a.npz";side=p.with_suffix(".npz.manifest.json");side.write_text("existing")
    with pytest.raises(DomainError):export(r,"npz",p)
    assert not p.exists() and side.read_text()=="existing"
