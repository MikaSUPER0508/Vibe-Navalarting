from shape import *
build()
orig=rows(p,spec,[])
def saved(rows0,parts):
 keys,pos,m,v=rows0
 m=m.copy()
 for n,i in enumerate(keys):
  u=parts[i];t=spec[u.get('id')]
  if t['cls'] not in [0,4] and t['weight']<0:
   m[n]=density(int(u.find('armor').get('value')))*v[n]
 return keys,pos,m,v
ref=saved(orig,p)
def sumhp(items):return sum(hp(u,stats(u,spec)[1]) for u in items.values())
refhp=sumhp(p)
bias=np.array([62162.,148249.,77820.])-np.array([ref[2].sum(dtype=float),ref[3].sum(dtype=float),refhp])
print('bias',bias,as_report(ref))
# fit small remaining stock discrepancy to its aggregate center
mask=[n for n,i in enumerate(ref[0]) if p[i].get('id') not in ['0','701']]
im=np.average(ref[1][mask],axis=0,weights=ref[2][mask].astype(float))
iv=np.average(ref[1][mask],axis=0,weights=ref[3][mask].astype(float))
def corrected(data,hp0):
 _,pos,m,v=data
 mass=m.sum(dtype=float)+bias[0];vol=v.sum(dtype=float)+bias[1]
 cm=(m.astype(float)@pos+bias[0]*im)/mass;cb=(v.astype(float)@pos+bias[1]*iv)/vol
 y,d=displacement_curve(pos[:,1],v)
 return dict(mass=mass,volume=vol,hp=hp0+bias[2],cm=cm.tolist(),cb=cb.tolist(),offset=(cm-cb).tolist(),wl=float(np.interp(mass,d,y)),at55=float(np.interp(.55,y,d)))
raw={i:u for i,u in (p|r.edits|r.additions).items() if i not in trim}
data=saved(rows(raw,spec,[]),raw)
pre=corrected(data,sumhp(raw))
print('before',corrected(ref,refhp),'base',pre)
T=50000.
mm=1600
rho=float(density(mm))
light,dense=np.linalg.solve([[.1,rho],[.2*12**.3,.2*mm**.3]],[T-pre['mass'],78000-pre['hp']])
vf=T-pre['at55']-dense
vh=light-vf
c=T/(pre['volume']+light+dense)
u=np.array([0.,4.76,6])*vh+np.array([0.,-4.68,0.])*vf
pivot=(c*(np.array(pre['cb'])*pre['volume']+u)-np.array(pre['cm'])*pre['mass']-.1*u)/((rho-c)*dense)
pivot[1]=-8.58
print('plan',vf,vh,dense,pivot)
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
for n,i in enumerate(trim):
 if n<10:t=block(i,[0,-4.68,10.8*n-48.6],20.4,vf/(20.4*107.5),10.75,12)
 elif n<15:t=block(i,pivot+[0,0,12*(n-12)],12,dense/(12*5*11.95),11.95,mm)
 else:t=block(i,[0,4.30+.46*((n-15)//6),14*((n-15)%6)-29],np.sqrt(vh*2/(18*13.95))-.18,.18,13.95,12,45.)
 r.edits[i]=t
def result(items):return corrected(saved(rows(items,spec,[]),items),sumhp(items))
print('pred',result(p|r.edits|r.additions))
out=D/'Schlieffen_V52.2.na'
r.details.update(trim=trim,baseline=corrected(ref,refhp),residual=bias.tolist(),prediction=result(p|r.edits|r.additions))
final=r.commit(out)
