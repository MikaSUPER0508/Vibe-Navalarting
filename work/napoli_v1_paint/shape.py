from base import *
import native_geometry as g
def hull(i,p):
 return i<=824 or 11500<i<11750 and col(p) in ['8C9696','787878'] and float(p.find('position').get('y'))<4.3
D={}
for i,p in enumerate(P):
 if p.get('id')!='0' or not hull(i,p) or col(p)!='8C9696':continue
 v=g.mesh(p)[0]
 for x,y,h in v[[3,9,15,21,27,33,39,45]].round(5):
  if x>0 and h%6==3 and y>=.249:
   a=D.setdefault(h,{});a[y]=max(x,a.get(y,0))
if __name__=='__main__':
 for h,a in sorted(D.items()):print(int(h),' '.join(str(round(float(a.get(y,0)),3)) for y in [.25,1.16,2.16,3.2,4.238,4.872,5.508,6.028,6.204]),max(a))
