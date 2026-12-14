from core40 import *
import os,zipfile,shutil
def get(k):return json.loads((H/(k+'.json')).read_text(encoding='utf8'))
c=read_path(final)[1];raw=final.read_bytes()
r=Revision(snapshot);render=get('V40_render')
assert v39.read_bytes()==snapshot.read_bytes()
assert render['sha256']==hash_bytes(raw) and render['supported_parts']==len(c) and not render['omitted_parts']
forward=0
for i,x in c.items():
 if x.get('id')=='701':
  base.check_forward(i,*ng.mesh(x));forward+=1
assert len(c)==len(list(base.BLOCK.finditer(raw)))
def pieces(s):return {int(base.ID.search(m[0])[1]):m[0] for m in base.BLOCK.finditer(s)}
a,b=pieces(r.raw),pieces(raw)
side=json.loads((W/'rails.json').read_text())['side']
assert all(a[i]==b[i] for i in side)
assert all(i in side for i,x in c.items() if x.get('id') in ('1293','1294','1295'))
gr=base.groups(read_path(final)[0])
for key,ids in gr.items():assert not (set(ids)-set(c))-(set(r.group[key])-set(r.parts))
n,bad=supports(c);assert not bad
m=survey_mesh(c)
checks={}
for y in [10.378,12.768,12.778,15.178,17.247,19.978,20.729,22.378,27.778]:
 q=cover(m,y-.0005)
 s=section(m,[i for i,x in c.items() if color(x)=='786A5D' and abs(m[i][1][1]-y)<.0001],y+.004)
 d=s.difference(q.buffer(.00085));assert d.area<.000001
 checks[y]=[s.area,d.area]
wood=get('wood')
for i in wood['wood']:
 v=verts(c[i]);idx=min((1,2,4),key=lambda b:max(np.linalg.norm((v-v[np.arange(8)^b])[:,[0,2]],axis=1)))
 assert max(abs(abs(v[:,1]-v[np.arange(8)^idx,1])-.01))<.00001 and c[i].get('ignorePhysics')=='true'
for i,j in wood['structural']:
 assert base.best_vertex_gap(verts(c[i]),verts(c[j]))[3]<.001
for k in ['wood_contacts','diagonal_seams']:
 if (W/(k+'.json')).exists():shutil.copyfile(W/(k+'.json'),H/(k+'.json'))
 for pair in get(k):
  i,j=map(int,pair.split('/'))
  assert base.best_vertex_gap(verts(c[i]),verts(c[j]))[3]<.001
wall=get('coamings')
for i,y in wall['edge_levels'].items():assert abs(verts(c[int(i)])[:,1].min()-(y-.05))<.00001
contacts=get('mesh_contacts')
assert not get('components') and not contacts['loose'] and not contacts['identical']
stats={'V39':hash_bytes(r.raw),'V40':hash_bytes(raw),'OBJ':hash_bytes(OBJ.read_bytes()),'Example':wall['example'],'total':len(c),'701':forward,'wall_count':len(wall['edge_levels']),'deck_layers':len(wood['wood']),'upper_support_m2':checks,'rail_posts':n,'new_rails':len(get('new_platforms')['rails']),'side_rails_kept':len(side),'upper_examined_y_max_at_least_8.04':contacts['examined'],'contact_test':'triangle SAT with 0.95 mm tolerance','game_runtime':False}
log('V40_audit',stats)
print(stats)
archive=H/'Schlieffen_V40_recovery.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for f in H.iterdir():
  if f.suffix in ('.py','.json','.png','.csv','.na'):z.write(f,'Schlieffen_V39.na' if f==snapshot else f.name)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and z.read(final.name)==raw and z.read('Schlieffen_V39.na')==r.raw
dest=SAVES/final.name
assert v39.read_bytes()==r.raw
if not dest.exists():
 temp=dest.with_suffix('.na.v40tmp')
 with temp.open('xb') as f:f.write(raw)
 assert temp.read_bytes()==raw
 os.rename(temp,dest)
assert dest.read_bytes()==raw
print(dest,archive.stat().st_size)
