from core40 import *
r=Revision(a2);p=r.parts
example=read_path(SAVES/'Example.na')[1]
edge=round(float(verts(example[4])[:,1].min()-verts(example[6])[:,1].min()),5)
thick=round(float(np.ptp(verts(example[5])[:,1])),5)
assert (edge,thick)==(.05,.01)
coam={}
def walls(ids,level):
 for i in ids:
  v=verts(p[i]);lo=v[:,1].min()
  assert abs(lo-level)<.49 and p[i].get('id')=='701',(i,lo,level)
  v[abs(v[:,1]-lo)<.00003,1]=level-edge
  r.mesh(i,v);coam[i]=level
walls(range(42013,42041,2),12.578)
walls(range(62015,62060,2),27.579)
walls([30025,30026,30027,130056,30031,30032,30033,30034,30035,*range(31000,31012),130042,130043,130044,130051,130052,130053],14.979)
walls([270090,270092,270093,270095,274162,274163,274176,274177,274292,274293,274294,274295,274296,274297],19.82)
walls([*range(10032,10040),274298,274299,274300,274301,274303,274304,274305,274306],18.149)
walls([240005,240006],22.179)
for a in (230020,230044):
 walls([a,a+1,*range(a+5,a+17)],15.178)
 walls(range(a+2,a+5),15.178)
# The short transverse coaming between the tower gallery and each solid round end.
cross=[]
for s in (-1,1):
 i=prism(r,[(s*4.0095,24.7515),(s*5.235,24.7515),(s*5.235,24.7725),(s*4.0185,24.7725)],22.129,23.406,62053)
 coam[i]=22.179;cross.append(i)
 # Take both narrow gallery bottoms up to the cross-deck line. The longitudinal slot in the reference stays open.
 for j in ([130038,130042] if s<0 else [130047,130051]):
  v=verts(r.edits.get(j,p[j]));v[abs(v[:,2]-32.7555)<.00002,2]=32.7545;r.mesh(j,v)
# The two diagonals at each forward stack pedestal have separate flanges and webs.
beams=[]
for s in [-1,1]:
 for a,b,c,d in [[(2.8515,9.669),(2.9385,9.5175),(7.065,11.898),(6.9765,12.051)],[(2.91,14.8455),(2.9775,15.0075),(6.978,13.3125),(6.909,13.149)]]:
  q=np.array([a,b,c,d])*[s,1]
  g=[prism(r,q,lo,hi,62053) for lo,hi in [(15.3165,15.336),(15.696,15.7155)]]
  narrow=q*.11+q[[1,0,3,2]]*.89
  g.append(prism(r,(narrow+q[[1,0,3,2]]*0+q)*.5,15.336,15.696,62053))
  beams.append(g)
# Gallery rails on the two inner returns outside the aft searchlights.
# Keep reference access slots free of infill.
c=r.commit(a3)
m=survey_mesh(c)
for i,level in coam.items():assert abs(verts(c[i])[:,1].min()-(level-edge))<1e-5
for g in beams:
 for a,y in [(g[0],15.325),(g[1],15.704),(g[2],15.49)]:
  q=cut(m[a][0],y)
  assert q.distance(section(m,range(43000,43013),y))<.001
  assert q.distance(section(m,[42,12391],y))<.001
for i in cross:
 assert cut(m[i][0],22.7).distance(section(m,[62006,62007],22.7))<.001
print(len(coam),len(beams))
log('coamings',dict(example=hash_bytes((SAVES/'Example.na').read_bytes()),offset=edge,wood=thick,edge_levels=coam,beams=beams,returns=cross))
