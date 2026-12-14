from options import *
for i in groups0:
 if V[i][:,2].max()<87.061 or V[i][:,1].min()<5.49:thin(i)
caps={}
for i in list(r.edits):
 v=V[i]
 if i in ids:continue
 for y in (3.0775,5.5):
  for sign in [-1,1]:
   if abs((v[:,1].max() if sign==1 else v[:,1].min())-y)>.0001:continue
   w=v.copy()
   if i in pairs:w[:,0]-=np.sign(v[:,0])*.12
   else:
    k=int(abs(v[1,0])>abs(v[0,0]))
    w[k::2,0]-=np.sign(v[k::2,0])*.12
   for k in range(8):
    if abs(w[k,1]-y)>.0001:
     b=k^2
     assert abs(w[b,1]-y)<.0001,(i,k)
     w[k]=w[b]+(w[k]-w[b])*.021/abs(w[k,1]-w[b,1])
   caps[part(r,w,i)]=i

baseparts=p|r.edits|r.additions
data=rows(baseparts,spec,[])
pre=report(baseparts)
print(pre)
_,pos,m,v=data
T=50000.
mx=m.astype(float)@pos
vx=v.astype(float)@pos
mu=12**.3*.2
A=1250
B=.2*A**.3
md=8e-3*A
vl,vd=np.linalg.solve([[.1,md],[mu,B]],[T-pre['mass_t'],78000-pre['HP']])
def solve(vl,vd,need):
 vf=need-vd;vh=vl-vf
 c=T/(v.sum(dtype=float)+vl+vd)
 y=4.76
 u=np.array([0.,y,6])*vh+np.array([0.,-4.62,0.])*vf
 pivot=(c*(vx+u)-mx-.1*u)/((md-c)*vd)
 pivot[1]=-8.67
 print('v',vf,vh,vd,'pivot',pivot,'diff',(mx+.1*u+md*vd*pivot-c*(vx+u+vd*pivot))/T)
 return vf,vh,pivot
vf,vh,pivot=solve(vl,vd,T-pre['volume_at_target_m3'])

def block(n,c,w,h,l,mm,angle=0.):
 x,y,z=c
 points=np.array([[x+sx*w*.5,y+sy*h*.5,z+sz*l*.5]for sz in (1,-1)for sy in (-1,1)for sx in (-1,1)])
 u=ng.make_vertex_hull(n,points,'626D70',0,mm,True,8)
 if angle:
  u.find('rotation').set('z',str(angle))
  for k,row in zip(ng.PRE,(points-c)@ng.rotation(u.find('rotation'))):
   for axis,val in zip('xyz',row):u.find('vertexData').set(k+axis,format(val,'.8f'))
 assert np.max(np.abs(verts(u)-points))<.00001
 return u
start=r.next_id
def layout(vf,vh,vd,loc):
 extra={}
 def place(*args):
  i=start+len(extra);extra[i]=block(i,*args)
 for z in np.arange(10)*10.8-48.6:
  place([0,-4.62,z],19.6,vf/(19.6*10*10.75),10.75,12)
 for z in np.arange(5)*12-24:
  place(loc+[0.,0.,z],12,vd/(12*5*11.95),11.95,A)
 for h in (4.30,4.76,5.22):
  for z in np.arange(6)*14-29:
   place([0,h,z],np.sqrt(vh*2/(18*13.95))-.18,.18,13.95,12,45.)
 return extra
def totals(ext):
 b=rows(ext,spec,[])
 seq=tuple(np.concatenate((x,y)) for x,y in zip(data,b))
 return dict(**as_report(seq),HP=pre['HP']+sum(hp(u,w) for u,w in zip(ext.values(),b[-1])))
for rnd in range(6):
 ext=layout(vf,vh,vd,pivot)
 a=totals(ext)
 if rnd==0:print(a)
 off=(T-a['mass_t'])/md
 vd+=off
 vf+=T-a['volume_at_target_m3']-off
 for j in [0,2]:pivot[j]-=a['mass_minus_buoyancy_m'][j]*T/(vd*(md-T/a['total_accounted_volume_m3']))
print(a)
for i,u in ext.items():assert r.add(u,('1',))==i
out=D/'Schlieffen_V52.1.na'
r.details.update(caps=caps,pre=pre,final=a,pairs=pairs,trim=list(ext),bow=ids)
f=r.commit(out)
print(report(f),len(f))

