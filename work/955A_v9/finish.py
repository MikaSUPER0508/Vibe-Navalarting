from copy import deepcopy
import json
from pathlib import Path
from shutil import copy2
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v8'))
from build_v8 import F,digest,mesh
from build_v4 import MANAGED
from install import install
from sail_curve import evaluate

HALF_GLOSS=45
PAINT_CHANNELS=('deckPaint','sidePaint','waterlinePaint','bottomPaint')


def change_materials(root, value):
    for part in root.findall('./ship/part'):
        color=part.find('color')
        assert color is not None and len(color.get('hex'))==6
        color.set('gloss',str(value))
        node=part.find('./advancedHullDesign/payload')
        if node is None:
            continue
        design=json.loads(node.text)
        for name in PAINT_CHANNELS:
            design['appearance'][name]['specularLevel']=value
        node.text=json.dumps(design,ensure_ascii=False,separators=(',',':'))


def verify_and_save():
    baseline=HERE/'Input_955A_V8.na'
    candidate=HERE/'955A_V9.na'
    expected=ET.parse(baseline)
    change_materials(expected,HALF_GLOSS)
    expected.write(candidate,encoding='utf-8',xml_declaration=True)
    readback=ET.parse(candidate)
    before=ET.parse(baseline)
    old=before.findall('./ship/part')
    parts=readback.findall('./ship/part')
    assert len(old)==len(parts)<=3200
    for src,p in zip(old,parts,strict=True):
        assert p.find('color').get('gloss')==str(HALF_GLOSS)
        restores=deepcopy(p)
        orig=src.find('color').get('gloss')
        if orig is None:
            restores.find('color').attrib.pop('gloss')
        else:
            restores.find('color').set('gloss',orig)
        old_node=src.find('./advancedHullDesign/payload')
        if old_node is not None:
            node=restores.find('./advancedHullDesign/payload')
            original_data=json.loads(old_node.text)
            new_data=json.loads(node.text)
            for channel in PAINT_CHANNELS:
                setting=new_data['appearance'][channel]
                assert setting['specularLevel']==HALF_GLOSS
                setting['specularLevel']=original_data['appearance'][channel]['specularLevel']
            assert new_data==original_data
            node.text=old_node.text
        assert ET.tostring(restores)==ET.tostring(src),p.get('instanceId')
    assert ET.tostring(before.find('./ship/partGroups'))==ET.tostring(readback.find('./ship/partGroups'))
    assert before.find('./ship').attrib==readback.find('./ship').attrib
    v=np.asarray([mesh(p)[0] for p in parts if p.get('id')=='701'])
    front=v[:,F[:2]]
    delta=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert (delta>0).all() and (np.cross(front[:,:,1]-front[:,:,0],front[:,:,2]-front[:,:,0])[:,:,2]>0).all()
    old_curve,new_curve=HERE/'SailBefore.txt',HERE/'SailAfter.txt'
    evaluate(baseline,old_curve,MANAGED)
    evaluate(candidate,new_curve,MANAGED)
    assert old_curve.read_bytes()==new_curve.read_bytes()
    report={'baseline_sha256':digest(baseline),'candidate_sha256':digest(candidate),
            'parts':len(parts),'ordinary_gloss':HALF_GLOSS,'custom_sail_gloss':HALF_GLOSS,
            'custom_sail_channels':PAINT_CHANNELS,'verified_701':len(v),
            'game_paint_mode':'PartPaintModeMapping.SemiGloss',
            'game_runtime_test':False}
    verified=HERE/'Verification.json'
    verified.write_text(json.dumps(report,indent=2),'utf-8')
    saved=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V9.na'
    log=HERE/'Installation.json'
    install(saved,candidate,log,source_name='955A_V8.na',verification_path=verified)
    out=HERE.parents[1]/'outputs'/'955A_V9'
    out.mkdir(exist_ok=True)
    for file in (candidate,verified,log):
        copy2(file,out/file.name)
    assert digest(saved)==digest(out/candidate.name)
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    verify_and_save()
