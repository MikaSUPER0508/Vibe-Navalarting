import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
import pytest

SCRIPTS=Path(__file__).resolve().parents[1]/"NavalArt_Agent_Kit/navalart-native-shipwright/scripts"
sys.path.insert(0,str(SCRIPTS))
spec=importlib.util.spec_from_file_location("parts_geo",SCRIPTS/"parts_geometry.py")
geo=importlib.util.module_from_spec(spec);spec.loader.exec_module(geo)

def dataset(tmp_path):
    p=tmp_path/"part.npz"
    np.savez_compressed(p,mesh0_vertices=[[0.,0,0],[1.,0,0],[0.,1,0]],
                       mesh0_faces=[[0,1,2]])
    entry=dict(file="part.npz",status="exported",sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
               nodes=[dict(meshes=[dict(key="mesh0",kind="render",enabled=True)])],issues=[])
    (tmp_path/"geometry-index.json").write_text(json.dumps(dict(parts={"726":entry})))
    return p

def test_load_and_world(tmp_path):
    dataset(tmp_path)
    v,f,e=geo.load(tmp_path,726)
    np.testing.assert_allclose(v,[[0,0,0],[1,0,0],[0,1,0]])
    part=ET.fromstring('<part id="726"><scale x="-2" y="3" z="1"/><rotation x="0" y="0" z="0"/><position x="5" y="6" z="7"/></part>')
    w,g,_=geo.from_part(tmp_path,part)
    np.testing.assert_allclose(w,[[5,6,7],[3,6,7],[5,9,7]])
    assert g.tolist()==[[0,2,1]]

def test_checksum(tmp_path):
    p=dataset(tmp_path);p.write_bytes(b"corrupt")
    with pytest.raises(ValueError,match="checksum"):geo.load(tmp_path,726)

def test_missing_collider(tmp_path):
    dataset(tmp_path)
    with pytest.raises(ValueError,match="No requested"):geo.load(tmp_path,726,"collider")

def test_runtime_rejected(tmp_path):
    for pid in (251,1669):
        with pytest.raises(ValueError,match="runtime"):
            geo.from_part(tmp_path,ET.fromstring(f'<part id="{pid}"/>'))
