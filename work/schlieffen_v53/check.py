from model import *
from geom import touch
out=Path('Schlieffen_V53.na');q=read(out)
tags=json.load(open('tags.json'))
kind={i:k for k,v in tags['tags'].items() for i in v}
for i in list(kind)+tags['edits']:
 T[i]=mesh(q[i]);B[i]=bounds(T[i])
keys=np.array(list(B));lo,hi=np.array(list(B.values())).transpose(1,0,2)
def contacts(i):
 l,h=B[i]
 return [int(j) for j in keys[((lo<=h+.001)&(hi>=l-.001)).all(1)] if j!=i and touch(T[i],T[j])]
if __name__=='__main__':
 adj={}
 for i in list(kind)+tags['edits']+[i for i,u in p.items() if u.get('id') in ('1252','313','1148') or 275418<=i<=275421]:
  adj[i]=contacts(i)
  if i in kind or i in tags['edits'] or not adj[i]:print(i,kind.get(i,'old'),adj[i])
 Path('contacts.json').write_text(json.dumps(adj,indent=1))
