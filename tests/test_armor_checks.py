import importlib.util
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import pytest

SCRIPTS=Path(__file__).resolve().parents[1]/"NavalArt_Agent_Kit/navalart-native-shipwright/scripts"
sys.path.insert(0,str(SCRIPTS))
from native_geometry import make_vertex_hull
spec=importlib.util.spec_from_file_location("armor_checks",SCRIPTS/"check_armor.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def fixture(tmp_path):
    root=ET.Element("root")
    ship=ET.SubElement(root,"ship")
    boxes=[(-2,-1,-2,2),(1,2,-2,2),(-1,1,-2,-1),(-1,1,1,2)]
    for i,(x0,x1,y0,y1) in enumerate(boxes,1):
        vertices=[[x1,y1,1],[x0,y1,1],[x1,y0,1],[x0,y0,1],
                  [x1,y1,-1],[x0,y1,-1],[x1,y0,-1],[x0,y0,-1]]
        ship.append(make_vertex_hull(i,vertices))
    save=tmp_path/"box.na"
    ET.ElementTree(root).write(save)
    manifest=tmp_path/"checks.json"
    data=dict(armor_instances=[1,2,3,4],
        sections=[dict(z=0,expected_cavities=1,cavity_seeds=[[0,0]])],
        thickness=[dict(instance=1,origin=[-3,0,0],direction=[1,0,0],min_m=.99,max_m=1.01)],
        clearance=[dict(center=[0,0,0],radius_m=.5,min_gap_m=.49)])
    return save,manifest,data

def run(tmp_path,edit=lambda d:None):
    save,manifest,data=fixture(tmp_path)
    edit(data)
    manifest.write_text(json.dumps(data))
    return mod.check(save,manifest)

def test_closed_box(tmp_path):
    result=run(tmp_path)
    assert result["passed"]
    assert result["results"]["sections"][0]["cavities"]==1
    assert result["results"]["thickness"][0]["measured_m"]==pytest.approx(1)
    assert result["results"]["clearance"][0]["surface_gap_m"]==pytest.approx(.5)

@pytest.mark.parametrize("kind",["opening","thin","overlap","inside","missing_hit","seed"])
def test_failures(tmp_path,kind):
    def edit(d):
        if kind=="opening": d["armor_instances"].remove(4)
        if kind=="thin": d["thickness"][0]["min_m"]=1.001
        if kind=="overlap": d["clearance"][0]["radius_m"]=1.1
        if kind=="inside": d["clearance"][0]["center"]=[1.5,0,0]
        if kind=="missing_hit": d["thickness"][0]["direction"]=[0,1,0]
        if kind=="seed": d["sections"][0]["cavity_seeds"]=[[3,0]]
    assert not run(tmp_path,edit)["passed"]

@pytest.mark.parametrize("kind",["zero","empty","unknown","coplanar","reverse"])
def test_invalid_input(tmp_path,kind):
    def edit(d):
        if kind=="zero": d["thickness"][0]["direction"]=[0,0,0]
        if kind=="empty": d["clearance"]=[]
        if kind=="unknown": d["armor_instances"]=[999]
        if kind=="coplanar": d["sections"][0]["z"]=1
        if kind=="reverse": d["thickness"][0]["min_m"]=2
    with pytest.raises((ValueError,KeyError)):
        run(tmp_path,edit)
