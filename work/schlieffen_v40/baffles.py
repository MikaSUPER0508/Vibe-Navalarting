from core40 import *
r=Revision(a1);p=r.parts
pairs=[];cases=[]
# Square cross sections at each height, with the inboard end clipped to the casing.
for s,front,w,opposite,top,old in [(-1,1,43161,43159,43158,274214),(1,1,43170,43168,43167,274215),(-1,0,43323,43325,43322,274216),(1,0,43332,43334,43331,274217)]:
 z,sign,edge,join,tip=(16.2405,1,3.385,2.45,1.0155) if front else (-13.3155,-1,3.415,2.565,1.008)
 body=range(43000,43013) if front else range(43172,43185)
 q=np.vstack([verts(p[i]) for i in body]);q=q[q[:,0]>0]
 zs,ix=np.unique(q[:,2],return_index=True)
 def breadth(d):return float(np.interp(z+sign*d,zs,q[ix,0]))
 # Match the stock bowl at the sill and the source arch above the opening.
 profiles=[(1.78,20.2935,1.75033308,20.2935),(1.7175,20.7885,1.6725,20.769),(1.4025,21.288,1.3665,21.255),(1.065,21.588,1.0155,21.5475),(.582,21.8385,.5655,21.792),(0.,21.9375,0.,21.888)]
 profiles.extend([(-d,y,-di,yi) for d,y,di,yi in profiles[-2::-1]])
 def point(x,y,t):return [s*x,y,z+sign*t]
 def inner(j,d,inside):
  if j==0:return join-(.0155 if inside else 0)
  if j<3:return max(breadth(d)-.0002,join-(1.78-d)*.755+(.015 if inside else 0))
  if j==3:return breadth(d)-.0002
  return breadth(d)-.021 if j<10 else 3.
 def arch(j):
  d,y,u,v=profiles[j]
  return [point(inner(j,d,False),y,d),point(inner(j,u,True),v,u),point(edge,y,d),point(edge,v,u)]
 def build(A,B,reuse=None):
  q=np.array(A[:2]+A[2:]+B[2:]+B[:2])
  try:g=orient(q)
  except ValueError:g=orient(q[[0,6,2,4,3,5,1,7]])
  if reuse:
   r.edits[reuse]=make_child(p[w],reuse,g,'6B777B');return reuse
  return part(r,g,w,'6B777B')
 def bottom(a):
  return [[x,18.334,z] for x,y,z in a]
 build(bottom(arch(0)),arch(0),w)
 build(bottom(arch(10)),arch(10),opposite)
 roof=[build(arch(j),arch(j+1),top if j==0 else None) for j in range(10)]
 pairs.extend([(a,b,4) for a,b in zip([w]+roof,roof+[opposite])])
 def diagonal(j):
  d,y,u,v=profiles[j]
  end=[point(breadth(1.065)-.0003,y,1.065),point(breadth(1.0155)-.0003,v,1.0155)]
  return end+arch(j)[:2]
 diag=[build(bottom(diagonal(0)),diagonal(0),old)]
 for j in range(3):
  a,b=diagonal(j),diagonal(j+1)
  if j==2:
   b[0][2]-=sign*.0004;b[1][2]-=sign*.0004
  diag.append(build(a,b))
 pairs.extend([(a,b,4) for a,b in zip(diag,diag[1:])])
 pairs.extend([(a,b,4) for a,b in zip(diag,[w]+roof[:3])])
 cases.append([w,opposite,roof,diag,list(body)])
c=r.commit(a2)
gaps(c,pairs,'diagonal_seams')
m=survey_mesh(c)
for w,b,roof,diag,body in cases:
 for h in (18.34,19.6,20.13,20.42,20.88,21.41):
  wall=section(m,diag,h);tube=section(m,body,h);covering=section(m,[w]+roof,h)
  assert wall.distance(tube)<.001 and wall.distance(covering)<.001,(h,wall.distance(tube),wall.distance(covering))
log('diagonal_cases',cases)
