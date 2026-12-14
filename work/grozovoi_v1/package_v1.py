from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
from build_v1 import OUT, MODEL, INPUT, D, digest, ET, GROUPS
from review_v1 import verify_native
from measure_joins import main as measure_joins

def main():
    data=verify_native()
    data['seams']=measure_joins()
    assert all(s['samples']==s['within_1_mm'] for s in data['seams'].values())
    data['source_transform']='OBJ uniform scale 15; same origin; +Z forward'
    data['baseline_parts']=len(ET.parse(INPUT).findall('./ship/part'))
    data['model_sha256']=digest(MODEL)
    data['baseline_sha256']=digest(INPUT)
    data['source_sha256']=digest(D.parent/'thunder_stage1'/'雷暴.obj')
    data['hull_only']=True
    data['anchors']=dict(previous_parts=296,parts=40,part_type=701)
    data['assembly_count_with_existing_superstructure_and_funnels']=data['parts']+443
    data['assembly_count_limit']=2000
    data['seam_tolerance_mm']=1
    data['seam_distance']='Maximum distance from sampled shared contour to either decoded section mesh.'
    assert data['assembly_count_with_existing_superstructure_and_funnels']<=data['assembly_count_limit']
    hull_groups=ET.parse(MODEL).findall('./ship/partGroups/group')
    data['groups_by_name']={g.get('name'):len(g.get('ids').split(',')) for g in hull_groups}
    report=OUT/'Grozovoi_V1_Verification.json'
    report.write_text(json.dumps(data,indent=2),encoding='utf-8')
    pic=OUT/'Grozovoi_V1_Comparison.png'
    dest=OUT.parent/'Grozovoi_V1.zip'
    staged=dest.with_suffix('.zip.tmp')
    with ZipFile(staged,'w',ZIP_DEFLATED,compresslevel=6) as z:
        for p in (MODEL,pic,report):
            z.write(p,p.name)
    with ZipFile(staged) as z:
        assert z.testzip() is None
        assert z.read(MODEL.name)==MODEL.read_bytes()
        assert z.read(pic.name)==pic.read_bytes()
    staged.replace(dest)
    print(dest, dest.stat().st_size, digest(dest))
if __name__=='__main__':
    main()

