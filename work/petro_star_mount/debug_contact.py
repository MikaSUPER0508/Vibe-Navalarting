from contact import *
root,byid=parts(D/'input.na');c=byid[26];o=xyz(c.find('position'));o[0]*=-1
ang=E.Element('rotation',x=c.find('rotation').get('x'),y=str(-float(c.find('rotation').get('y'))),z=str(-float(c.find('rotation').get('z'))))
for k in 'xyz':ang.set(k,format(float(np.float32(ang.get(k))),'.9g'))
r=G.rotation(ang);vv=[local_vertices(byid[i]) for i in range(26,31)]
for i,v in enumerate(vv):
    v[:,0]*=-1;vv[i]=v[[1,0,3,2,5,4,7,6]]
fp=footprint_of(vv);s=hull_skin(root,byid,o,r,fp);h0=skin_height(s,[0,0]);print('skin',[(q['id'],q['face'],q['p'].area,q['abc'].tolist()) for q in s]);print('before',gap_proof(vv,s))
for v in vv:
    for j,p in enumerate(v):
        if p[2]<.01:v[j,2]=skin_height(s,p[:2])-h0
ss=[dict(t,abc=t['abc']-np.array([0,0,h0])) for t in s]
print('after',gap_proof(vv,ss));print('v',vv[0].tolist())
for i,v in enumerate(vv):
    for j,t in enumerate(v[G.F]):
        if np.cross(t[1]-t[0],t[2]-t[0])[2]>=-1e-12:continue
        abc=plane(t);p=Polygon(t[:,:2])
        for q in ss:
            for ov in poly_items(p.intersection(q['p'])):
                xy=np.asarray(ov.exterior.coords)[:,:2];gp=np.c_[xy,np.ones(len(xy))]@(abc-q['abc'])
                if gp.max()>.01:print('BAD',i,j,q['id'],q['face'],gp.tolist(),xy.tolist(),abc.tolist(),q['abc'].tolist(),ov.area)
