from hydro import *
q=Revision(W/'Schlieffen_V52.7.na').parts
info=calibrated(q);mass=info['mass'];vol=info['volume']
ext={}
for i,u in q.items():
 k=u.get('id');s=xyz(u,'scale');R=ng.rotation(u.find('rotation'))
 if k=='701':
  t=u.find('vertexData')
  size=np.ptp(np.array([[float(t.get(l+c)) for c in 'xyz'] for l in ng.PRE]),axis=0)
 elif k=='0':
  t=u.find('data');size=[max(float(t.get(x+'Width'))+max(0,float(t.get(x+'Spread'))) for x in ['front','back']),float(t.get('height')),float(t.get('length'))]
 elif boxes.get(k):size=boxes[k][1]
 else:continue
 rad=abs(R@(s*size))/2
 ext[i]=[xyz(u)-rad,xyz(u)+rad]
E=np.array(list(ext.values()))
lo=E[:,0].min(0);hi=E[:,1].max(0)
width,height,length=hi-lo
print(lo,hi,hi-lo)
for j in range(3):
 for n in (E[:,0,j].argmin(),E[:,1,j].argmax()):
  idx=list(ext)[n];print(idx,q[idx].get('id'),ext[idx])
drag=np.clip((width*height)**.06-.74,.01,2)
wet_ratio=mass/vol
coef=drag*wet_ratio
dt=.02
def need(v):
 resistance=coef*(mass*v+4*v*v)+mass*max(0,v-2.43*length**.5)**2*wet_ratio
 return resistance*v*(1-dt*coef)/109.5
actual=150000+150000**.95+(mass/1000)**.3
lo1,hi1=0,50
for _ in range(48):
 v=(lo1+hi1)/2
 if need(v)<actual:lo1=v
 else:hi1=v
print(drag,wet_ratio,coef,2.43*length**.5,need(35),actual,v)
print([i for i,u in q.items() if u.find('engine') is not None])
(W/'power.json').write_text(json.dumps(dict(mass=mass,volume=vol,width=width,height=height,length=length,drag=drag,wet_ratio=wet_ratio,step=dt,target=35,required=need(35),installed=actual,estimate=v),indent=2))

