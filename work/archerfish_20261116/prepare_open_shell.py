import bpy,bmesh,numpy as np,math,json
from pathlib import Path
D=Path(__file__).resolve().parent;d=np.load(D/'hull_source.npz')
rows=[]
for angle in [1.,3.,5.]:
    bm=bmesh.new();vs=[bm.verts.new(q) for q in d['v']]
    for f in d['f']:
        try:bm.faces.new([vs[int(i)] for i in f[::-1]])
        except ValueError:pass
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001);bm.normal_update()
    bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(angle),use_dissolve_boundaries=False,verts=list(bm.verts),edges=list(bm.edges),delimit=set())
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4],quad_method='FIXED',ngon_method='BEAUTY')
    bm.normal_update()
    bmesh.ops.join_triangles(bm,faces=[f for f in bm.faces if len(f.verts)==3],angle_face_threshold=math.radians(6),angle_shape_threshold=math.radians(175),cmp_seam=False,cmp_sharp=False,cmp_uvs=False,cmp_vcols=False,cmp_materials=False)
    bm.normal_update();bm.verts.ensure_lookup_table();bm.verts.index_update();bm.faces.index_update()
    v=np.array([v.co[:] for v in bm.verts]);norm=np.array([v.normal[:] for v in bm.verts]);f=[[v.index for v in face.verts] for face in bm.faces]
    row=dict(angle=angle,faces=len(f),vertices=len(v),quads=sum(len(x)==4 for x in f),triangles=sum(len(x)==3 for x in f),ngons=sum(len(x)>4 for x in f),boundary_edges=sum(e.is_boundary for e in bm.edges))
    (D/f'open_shell_{angle:g}.json').write_text(json.dumps(dict(v=v.tolist(),normals=norm.tolist(),f=f,report=row)),encoding='utf-8');rows.append(row);bm.free()
print(json.dumps(rows,indent=2))
