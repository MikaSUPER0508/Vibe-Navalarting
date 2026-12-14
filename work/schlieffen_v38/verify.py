import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from shapely import Polygon
from shapely.ops import unary_union

from refit import (D, INPUT, FINAL, RED_DONE, STACKS_DONE, Revision, ng, base, hash_bytes, SAVES, OBJ,
                   read_path, verts, seam_distance)
from platforms import cut, survey_mesh, seatings, section
from survey import source_hull,source_platforms,platforms,examine

sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
from audit_na import load_bytes


def review():
    r = Revision(FINAL)
    root,parts = r.root,r.parts
    for iid,p in parts.items():
        if p.get('id')=='701':
            base.check_forward(iid,*ng.mesh(p))
    assert len(root.findall('./ship/part'))==len(parts)
    assert all(set(ids)<=set(parts) for ids in r.group.values())
    assert load_bytes(r.raw,str(FINAL)).report['passed']
    current=hash_bytes(INPUT.read_bytes())
    for path in [RED_DONE,STACKS_DONE,FINAL]:
        info=json.loads((D/(path.stem+'_check.json')).read_text('utf-8'))
        assert current==info['input_sha256']
        current=hash_bytes(path.read_bytes())
        assert info['output_sha256']==current
    m=survey_mesh(parts)
    cache=np.load(D.parent/'schlieffen_v36/upper_stock.npz')
    vents=[]
    for i,p in parts.items():
        if p.get('id')!='1148':
            continue
        def vec(tag):
            return np.array([float(p.find(tag).get(k)) for k in 'xyz'])
        t=cache['1148']*vec('scale')@ng.rotation(p.find('rotation')).T+vec('position')
        if not 22.<vec('position')[1]<24.:
            continue
        start=43000 if vec('position')[2]>0 else 43172
        ring=250001 if start==43000 else 250043
        body=section(m,range(start,start+13),23.037)
        cap=section(m,range(ring,ring+28,2),23.039)
        # Pipe walls can be hollow. Use their individual outer footprints.
        profile=Polygon(t.reshape(-1,3)[:,[0,2]]).convex_hull
        assert t[:,:,1].min()<23.038<t[:,:,1].max()
        assert body.intersection(profile).area>.01 and cap.intersection(profile).area>.005,i
        vents.append(i)
    assert len(vents)==34
    for i,low,high in [(274162,270075,10059),(274163,270077,10059),
                       (274176,270081,10063),(274177,270083,10063)]:
        foot=cut(m[i][0],20.2)
        assert foot.difference(cut(m[low][0],19.97).buffer(.001)).is_empty
        upper=section(m,[k for k,(t,lo,hi) in m.items() if lo[1]<20.65<hi[1] and
                         hi[2]>22.2 and lo[2]<24.35],20.65)
        assert foot.intersection(upper).area > .9*foot.area
    decks=set(r.group['4'])|{i for i,p in parts.items() if p.find('color').get('deckType')=='Wooden'}
    loose=seatings(parts,m,decks)
    assert not [s for s in loose if s['base']>10]
    surfaces=list(source_platforms(source_hull()))
    differences,_=examine(surfaces,platforms(parts,m))
    summary={'sha256':current,'source_obj':str(OBJ),'obj_scale':15,'bow':'+Z',
             'source_sha256':hash_bytes(OBJ.read_bytes()),'parts':len(parts),
             'all_701_forward_and_positive':True,'pipes_checked':vents,'deck_candidates':len(decks),
             'seating_screen_flags':loose,'planar_regions':len(surfaces),
             'source_projection_differences':differences,'game_loaded':False}
    (D/'verification.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf-8')
    print(len(parts),current,len(vents),len(decks),len(surfaces))


def publish():
    source=SAVES/'Schlieffen_V37.na'
    dest=SAVES/FINAL.name
    assert source.read_bytes()==INPUT.read_bytes()
    data=FINAL.read_bytes()
    render=json.loads((D/'V38_render.json').read_text('utf-8'))
    assert hash_bytes(data)==render['sha256']
    previews=[Path(v['file']) for v in render['views']]
    assert len(previews)==10
    for view in previews:
        with Image.open(view) as im:
            im.verify()
    if not dest.exists():
        with tempfile.NamedTemporaryFile(dir=SAVES,suffix='.pending',delete=False) as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            temp=Path(out.name)
        try:
            assert temp.read_bytes()==data and source.read_bytes()==INPUT.read_bytes()
            os.rename(temp,dest)
        finally:
            temp.unlink(missing_ok=True)
    assert dest.read_bytes()==data
    files=[INPUT,RED_DONE,STACKS_DONE,FINAL,*previews,*D.glob('*.py'),*D.glob('*_check.json'),
           D/'verification.json',D/'V38_render.json',D/'views.json']
    files+=[D.parent/'schlieffen_v37'/f for f in ['repair_stages.py','survey.py','interfaces.py','render_final.py']]
    record={'installed':str(dest),'verified':True,'sha256':hash_bytes(data),'original':str(source),
            'hashes':{f.name:hash_bytes(f.read_bytes()) for f in files}}
    (D/'installation.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),'utf-8')
    bundle=D/'Schlieffen_V38_Recovery.zip'
    with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in [*files,D/'installation.json']:
            z.write(f,f.name)
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None
        assert all(hash_bytes(z.read(k))==v for k,v in record['hashes'].items())
    print(dest,bundle,bundle.stat().st_size)


if __name__=='__main__':
    review()
    if '--publish' in sys.argv:
        publish()
