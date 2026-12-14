from decks import *
from shapely.geometry import Point
import json

src=np.concatenate(list(source().values()))
A,G=read(HERE.parent/'input.na')
B,G2=read(ROOT/'work/schlieffen_v24/finish_guards.na')
def inspect(xz,ylo,yhi,up=True):
    print('source',xz,ylo,yhi)
    v=src.reshape(-1,3);lo,hi=src.min(1),src.max(1)
    n=np.cross(src[:,1]-src[:,0],src[:,2]-src[:,0])[:,1]
    q=src[(lo[:,0]<xz[2])&(hi[:,0]>xz[0])&(lo[:,2]<xz[3])&(hi[:,2]>xz[1])&(lo[:,1]>ylo)&(hi[:,1]<yhi)&(np.ptp(src[:,:,1],axis=1)<.02)&((n>1e-5) if up else (n<-1e-5))]
    for y in sorted(set(np.round(q[:,:,1].mean(1),3))):
        p=polyunion([Polygon(t[:,[0,2]]) for t in q[abs(q[:,:,1].mean(1)-y)<.00055]]).intersection(box(*xz))
        for s in polygons(p):
            if s.area>.025:
                print(y,round(s.area,3),np.round(s.bounds,4).tolist(),list(s.simplify(.022).exterior.coords)[:24])
def local(parts,xz,ylo,yhi,all=False):
    print('current',xz,ylo,yhi)
    for i,p in parts.items():
        v=world(p); a,b=v.min(0),v.max(0)
        if len(v)>1 and a[0]<xz[2] and b[0]>xz[0] and a[2]<xz[3] and b[2]>xz[1] and a[1]<yhi and b[1]>ylo and b[2]-a[2]>.01:
            print(desc(i,p), (p.find('position').attrib if all else ''))
def study():
    home=Path(os.environ['LOCALAPPDATA']).parent/'LocalLow/RZEntertainment/NavalArt/ShipSaves'
    for n in ['Schlachtschiff H.na', 'KMS Württemberg.na']:
        parts,_=read(home/n)
        by=defaultdict(list)
        wood=[]
        thin=[(i,p,world(p)) for i,p in parts.items() if p.get('id') in ('0','701')]
        for i,p,v in thin:
            a,b=v.min(0),v.max(0); t=b-a
            if 7<a[1]<28 and 13<b[2]<85 and .004<t[1]<.35 and min(t[0],t[2])>.20:
                by[round(b[1],1)].append((i,p,v))
                if p.find('color').get('deckType')=='Wooden':wood.append((i,p,v))
        print(n,'separate floors',[(k,len(v),sum(p.find('color').get('deckType')=='Wooden' for i,p,a in v)) for k,v in sorted(by.items()) if len(v)>2])
        for i,p,w in sorted(wood,key=lambda q:-outline(q[1]).area)[:11]:
            a,b=w.min(0),w.max(0)
            q=outline(p)
            nearby=[(j,r) for j,r,v in thin if j!=i and abs(v[:,1].max()-a[1])<.02 and v[:,0].max()>a[0] and v[:,0].min()<b[0] and v[:,2].min()<b[2] and v[:,2].max()>a[2] and outline(r).intersection(q).area>.2]
            print('wood',desc(i,p),'support',[(j,r.get('id'),round(outline(r).intersection(q).area,2)) for j,r in nearby[:12]])
if __name__=='__main__':
    inspect([0,32.69,7.65,39.2],14.8,16.2)
    inspect([0,32.69,7.65,39.2],14.8,16.2,False)
    inspect([0,39.2,8,47],14.8,15.25)
    inspect([-8,19,8,27],10.22,10.42)
    local(A,[0,32.7,7.7,39.1],15.169,15.21)
    print('old missing shapes')
    for i in (30022,30027,30028,30029,30030,30135,30136,30161,30162,62167):print(i,world(B[i]).round(5).tolist() if i in B else None)
    local(A,[6,39.68,9,46.8],15.177,16.65)
    study()
