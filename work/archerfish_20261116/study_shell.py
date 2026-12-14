import bpy,bmesh,numpy as np,math,json
from pathlib import Path
D=Path(__file__).resolve().parent;d=np.load(D/'hull_source.npz')
rows=[]
for angle in [.2,1.,3.,5.,8.]:
    bm=bmesh.new();vs=[bm.verts.new(q) for q in d['v']]
    for f in d['f']:
        try:bm.faces.new([vs[int(i)] for i in f[::-1]])
        except ValueError:pass
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001);bm.normal_update()
    before=len(bm.faces)
    bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(angle),use_dissolve_boundaries=False,verts=list(bm.verts),edges=list(bm.edges),delimit=set())
    bm.normal_update();bm.verts.ensure_lookup_table();bm.verts.index_update();bm.faces.index_update()
    # Keep exact source boundary vertices: real holes are never removed.
    v=np.array([v.co[:] for v in bm.verts]);f=[[v.index for v in face.verts] for face in bm.faces]
    row=dict(angle=angle,before=before,faces=len(f),vertices=len(v),tri_equivalent=sum(len(x)-2 for x in f),quads=sum(len(x)==4 for x in f),ngons=sum(len(x)>4 for x in f),boundary_edges=sum(e.is_boundary for e in bm.edges))
    (D/f'shell_dissolve_{angle:g}.json').write_text(json.dumps(dict(v=v.tolist(),f=f,report=row)),encoding='utf-8');rows.append(row);bm.free()
print(json.dumps(rows,indent=2))
