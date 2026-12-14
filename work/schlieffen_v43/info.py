import sys
sys.path.insert(0,'../schlieffen_v41')
from job import *
K=Path(__file__).resolve().parent
base.HERE=K
r=Revision(K/'input.na');p=r.parts
old=Revision(K.parent/'schlieffen_v42/Schlieffen_V42.na').parts
marks=['FF0000','FFFF00','00FF00']
def show(i):
 u=p[i];k=u.get('id')
 v=verts(u) if k=='701' else posts(u) if k in ['1299','1300','1301'] else xyz(u)[None,:]
 print(i,k,color(u),color(old[i]) if i in old else '-',*np.round(v.min(0),4),*np.round(v.max(0),4))
if __name__=='__main__':
 print(len(p),len(p.keys()&old.keys()))
 for i,u in p.items():
  if color(u) in marks:show(i)
 print(p[30054].attrib)
