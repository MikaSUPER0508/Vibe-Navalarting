from job import *
import zipfile,os
a=Revision(inp);b=Revision(target);c=b.parts
def blocks(r):return {int(base.ID.search(m[0])[1]):m[0] for m in base.BLOCK.finditer(r.raw)}
x,y=blocks(a),blocks(b)
protected=[i for i,u in a.parts.items() if u.get('id') in ('88','1293','1294','1295')]
assert all(x[i]==y[i] for i in protected)
count=0
for i,u in c.items():
 if u.get('id')=='701':
  base.check_forward(i,*ng.mesh(u));count+=1
def load(k):return json.loads((J/(k+'.json')).read_text(encoding='utf8'))
cr=load('crane')
assert all(i in c for i in cr['ids'])
for i,line in cr['ropes'].items():
 u=c[int(i)]
 t=np.array([[float(u.find('rope').get(k+q)) for q in 'XYZ'] for k in ['start','end']])
 assert np.max(abs(t-line))<1e-6 and np.linalg.norm(t.mean(0)-xyz(u))<.001
assert not staircheck(c)
n,bad=supports(c);assert not bad
sha=hash_bytes(target.read_bytes())
assert sha==load('V41_render')['sha256']
for src,dst in [(inp,first),(first,second),(second,target)]:
 d=load(dst.stem+'_check')
 assert hash_bytes(src.read_bytes())==d['input_sha256'] and hash_bytes(dst.read_bytes())==d['output_sha256']
save('verify',dict(sha256=sha,parts=len(c),forward701=count,unchanged=len(protected),stairs=sum(u.get('id')=='318' for u in c.values()),posts=n,ropes=len(cr['ropes'])))
print(load('verify'))
archive=J/'Schlieffen_V41_recovery.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for f in J.iterdir():
  if f.suffix in ('.na','.json','.png','.py') and f.name!='prior.na':z.write(f,f.name)
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
dest=SAVES/target.name
assert (SAVES/final.name).read_bytes()==inp.read_bytes(),'source changed'
if not dest.exists():
 tmp=dest.with_suffix('.na.v41tmp')
 with tmp.open('xb') as fd:fd.write(target.read_bytes())
 os.rename(tmp,dest)
assert dest.read_bytes()==target.read_bytes()
print(dest)
