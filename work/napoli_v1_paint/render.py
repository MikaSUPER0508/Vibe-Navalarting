from base import *
import native_geometry as g,sys
def render(file,out):
 tris=[];cols=[]
 for p in E.parse(file).findall('ship/part'):
  if p.get('customPartId') or p.get('kinematicPartId'):continue
  mesh=g.mesh(p)
  if 14100<=int(p.get("instanceId"))<14124:
   from names import stock,xyz
   char=chr(int(p.get("id"))-1102)
   mesh=(stock[char]*xyz(p,"scale")@g.rotation(p.find("rotation")).T+xyz(p,"position"),stock[char+"f"])
  if mesh is None:continue
  v,f=mesh
  if p.get("instanceId")!="130" and len(v)==48 and all(float(p.find('data').get(k,1))==0 for k in ('upCurve','downCurve')):
   v=v[[21,3,15,9,45,27,39,33]];f=g.F
  tris.extend(v[f]);cols.extend([list(bytes.fromhex(col(p)[:6]))]*len(f))
 t=np.array(tris);rgb=np.array(cols);N=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);N/=np.maximum(1e-10,np.linalg.norm(N,axis=1)[:,None])
 imgs=[]
 for s in [1,0,-1]:
  scale=14;W=250*scale;H=(56 if s else 36)*scale
  a,b,c=(t[:,:,[2,1,0] if s else [2,0,1]]*[(s or -1)*scale,-scale,s or 1]+[W/2,(46 if s else 18)*scale,0]).transpose(1,0,2)
  B=b-a;L=c-a;det=B[:,0]*L[:,1]-B[:,1]*L[:,0]
  x,y=np.ceil(np.minimum(np.minimum(a,b),c)[:,:2]).astype(int).T
  w,h=(np.floor(np.maximum(np.maximum(a,b),c)[:,:2]).astype(int).T-[x,y]+1)
  cnt=w*h*(abs(det)>1.e-7);j=np.nonzero(cnt)[0]
  depth=np.full(W*H,-999.);im=np.full((W*H,3),[218,225,230],np.uint8)
  for k in range(0,len(j),5000):
   q=j[k:k+5000];i=np.repeat(q,cnt[q]);r=np.arange(len(i))-np.repeat(np.cumsum(cnt[q])-cnt[q],cnt[q])
   X=x[i]+r%w[i];Y=y[i]+r//w[i];dx=X-a[i,0];dy=Y-a[i,1]
   u=(dx*L[i,1]-dy*L[i,0])/det[i];v=(dy*B[i,0]-dx*B[i,1])/det[i]
   ok=(u>=-1e-8)&(v>=-1e-8)&(u+v<=1.00000001)&(X>=0)&(X<W)&(Y>=0)&(Y<H)
   pix=(X+W*Y)[ok];i=i[ok];d=a[i,2]+B[i,2]*u[ok]+L[i,2]*v[ok]
   np.maximum.at(depth,pix,d);keep=depth[pix]==d;i=i[keep]
   im[pix[keep]]=np.clip(rgb[i]*(.66+.36*abs(N[i,0 if s else 1,None])),0,255)
  imgs.append(im.reshape(H,W,3))
 im=Image.fromarray(np.vstack(imgs));im.save(out+'.png');im.resize((1500,888)).save(out+'.jpg',quality=96)
if __name__=='__main__':render(*sys.argv[1:])


