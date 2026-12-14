from extra import *
for s in [-1,1]:
 z=42.18;ang=np.arctan2(7.0005,3.978);x=7.4925-(z-39.678)*3.978/7.0005
 def loc(u,v,y):
  return [s*(x+np.sin(ang)*u+np.cos(ang)*v),y,z+np.cos(ang)*u-np.sin(ang)*v]
 def walk(u,U,v,V,y,Y):
  return plate([loc(a,b,h) for a,b in [(u,v),(u,V),(U,V),(U,v)] for h in [y,Y]],'crossing')
 walk(-.23,.32,-.417,.417,16.34,16.4)
 for sign in [-1,1]:
  span(loc(-.19,.38*sign,16.4),loc(.28,.38*sign,16.4),.85)
  for h in [10.66,12.47,14.28,15.88]:
   walk(-.01,.35,.184*sign-.025,.184*sign+.025,h,h+.042)
  for h in [15.31,16.08]:
   walk(-.26,-.025,.184*sign-.025,.184*sign+.025,h,h+.042)
 for u,Y,k,H0 in [(.35,10.388,797,5.015),(-.26,15.188,791,1.015)]:
  i=add(k,loc(u,0,Y),[1,(16.4-Y)/H0,1],s*np.degrees(ang),'5A666D','cross_ladders',False)
  remember(i)
# German rafts with stowage brackets clear of the access ways
for s in [-1,1]:
 for z in [-22.25,-19.42,-12.25,13.28,18.42,21.47]:
  y=6.805;x=9.
  pos=[s*(x+.225),y,z];scale=[.81,.81,.89];rot=[0,90*s,0]
  a=test(264,pos,scale,rot)
  if blocked(a):continue
  i=add(264,pos,scale,rot,'847463','rafts',False);remember(i)
  for zz in [z-.425,z+.425]:
   j=pad(s*(x+.047),zz,.11,.08,y-.61,y+.61,'racks','515B5F');remember(j)
# Exposed side windows. Same pitch within each gallery, interruptions at ladders and doors.
for s in [-1,1]:
 for x,y,zlist in [(9,6.917,[-29.3,-25.42,-23.99,-18.05,-15.1,-10.7,-8.92,-7.08,-5.24,-3.4,-1.56,.28,2.12,3.96,5.8,7.64,9.48,11.32,14.8,16.6,19.93,22.82,25.32]),(7.4925,9.412,[39.25,40.58,41.84,44.47]),(1.5075,6.13,[-60.15,-66.1,-68.29])]:
  for z in zlist:
   if len(r.additions)>=400:break
   pos=[(x-.003)*s,y,z];scale=[1.1,.84,.84];rot=[0,0 if s>0 else 180,0]
   t,l,h=test(1042,pos,scale,rot)
   # Require contact with the wall itself, reject other objects
   target=[i for i in nearby(l-.01,h+.01) if i in p and p[i].get('id')=='701' and touch(t,M[i][0],.0002)]
   if not target or blocked((t,l,h),target+[i for i in nearby(l-.04,h+.04) if i in p and p[i].get('id')=='701'],.04):continue
   i=add(1042,pos,scale,rot,'394349','ports',False);remember(i)
if __name__=='__main__':
 c=stage('candidate')
 print(len(c),len(r.additions))
 for i in tags['cross_ladders']+tags['fixed_ladders']+tags['lifebuoys']:
  print(i,query(new[i],M),blocked(new[i],[i]+list(query(new[i],M))))
 print({k:len(v) for k,v in tags.items()})

