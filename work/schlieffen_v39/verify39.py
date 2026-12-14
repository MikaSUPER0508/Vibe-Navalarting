from common39 import *
import zipfile,os
from collections import Counter
def verify():
 raw=out.read_bytes()
 root,c=read_path(out)
 v38=SAVES/'Schlieffen_V38.na'
 assert marked.read_bytes()==v38.read_bytes()
 old=Revision(marked)
 side=json.loads((W/'rails.json').read_text())['side']
 def pieces(data):return {int(base.ID.search(m[0])[1]):m[0] for m in base.BLOCK.finditer(data)}
 oldraw=pieces(old.raw);newraw=pieces(raw)
 assert all(oldraw[i]==newraw[i] for i in side)
 assert len(newraw)==len(c)
 assert not {140001,140002}&set(c)
 for k,members in base.groups(root).items():assert not (set(members)-c.keys())-(set(old.group[k])-old.parts.keys())
 assert all(color(x) not in ('FF0000','FFFF00','00FF00','0000FF') for x in c.values())
 count=0
 for i,x in c.items():
  if x.get('id')=='701':
   base.check_forward(i,*ng.mesh(x));count+=1
  if i in old.parts and old.parts[i].get('ignorePhysics')=='true' and x.get('ignorePhysics')!='true':
   assert i in json.loads((W/'rails.json').read_text())['panels']
 for f in ['green_seams','red_seams','coamings','deck_seams','stack43000','stack43172']:
  pairs=json.loads((W/(f+'.json')).read_text())
  for key,ds in pairs.items():
   i,j=map(int,key.split('/'))
   if f=='red_seams' and c[i].get('id')!='701':continue
   assert base.best_vertex_gap(verts(c[i]),verts(c[j]))[0]<.001
 fit=json.loads((W/'native_fit.json').read_text())
 rings=json.loads((W/'original_rings.json').read_text())
 ring_ids=[i for y,ids,s in rings for i in ids]
 assert all(c[i].get('id') in ('1513','1514','1515') and pieces((W/'05_original.na').read_bytes())[i]==newraw[i] for i in ring_ids)
 db=np.load(W.parent/'schlieffen_v36/upper_stock.npz');m=survey_mesh(c)
 pipes=[]
 for case in json.loads((W/'stack_results.json').read_text()):
  body=section(m,case['body'],22.62)
  caps=[(h,section(m,case['cap'],h)) for h in [23.06,23.12,23.18,23.24,23.3,23.36]]
  for i,x in c.items():
   if x.get('id')!='1148' or abs(xyz(x)[2]-xyz(c[case['body'][6]])[2])>7:continue
   t=stock(x,db['1148'])
   assert body.intersection(cut(t,22.62)).area>.1
   assert max(q.intersection(cut(t,h)).area for h,q in caps)>.001
   pipes.append(i)
 assert len(set(pipes))==34
 render=json.loads((W/'V39_render.json').read_text())
 assert render['sha256']==hash_bytes(raw) and len(render['omitted_parts'])==0 and render['supported_parts']==len(c)
 data=dict(final_sha256=hash_bytes(raw),input_sha256=hash_bytes(old.raw),source_obj_sha256=hash_bytes(OBJ.read_bytes()),total=len(c),verified_701=count,side_unchanged=len(side),original_ring_parts=Counter(c[i].get('id') for i in ring_ids),anchors=sum(q['posts'] for q in fit),pipes=len(pipes),posts=len(json.loads((W/'post_support.json').read_text())),preview_parts=render['supported_parts'],game_loaded=False)
 print(data)
 report('V39_audit',data)
 return raw
if __name__=='__main__':
 raw=verify()
 z=W/'Schlieffen_V39_recovery.zip'
 with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as a:
  for path in W.iterdir():
   if path.name in ('input.na','stock.npz','stock.json','other_stock.npz','open_stock.npz'):continue
   if path.suffix in ('.py','.json','.na','.png'):
    a.write(path,'Schlieffen_V38.na' if path==marked else path.name)
 with zipfile.ZipFile(z) as a:assert a.testzip() is None and a.read(out.name)==raw and a.read('Schlieffen_V38.na')==marked.read_bytes()
 target=SAVES/out.name
 assert marked.read_bytes()==(SAVES/'Schlieffen_V38.na').read_bytes()
 if not target.exists():
  tmp=target.with_suffix('.na.v39tmp')
  with tmp.open('xb') as fh:fh.write(raw)
  assert tmp.read_bytes()==raw
  os.rename(tmp,target)
 assert target.read_bytes()==raw
 print(target,z.stat().st_size)
