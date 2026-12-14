from build_v2 import *
from PIL import Image, ImageDraw

S=ET.parse(OUT/'Grozovoi_V2_Marked_Input.na').find('ship')
PARTS={int(p.get('instanceId')):p for p in S.findall('part')}
GROUPS={g.get('name'):[int(i) for i in g.get('ids').split(',')] for g in S.findall('./partGroups/group')}

def triangles(groups):
    return np.concatenate([v[f] for g in groups for i in GROUPS[g]
                           if (answer:=N.mesh(PARTS[i])) is not None for v,f in [answer]])

if __name__=='__main__':
    from review_v2 import get, angle
    t,c,_=get(OUT/'Grozovoi_V2_Marked_Input.na')
    views=[([0,0,-1],[0,1,0],[1,0,0],(-69,68,-5.3,7.3),10)]
    im,_=preview.raster(t,c,*views[0][:2],views[0][3],views[0][4],views[0][2])
    im.save(D/'marked_v3.png')
    for g in ['Hull Midbody','Deck','Upper Screens','Bow Hull','Stern Hull','Deck Edges','Shafts and Rudder']:
        parts=[]
        for i in GROUPS[g]:
            result=N.mesh(PARTS[i])
            if result is None:continue
            v,f=result
            parts.append((i,round(float(v[:,2].min()),4),round(float(v[:,2].max()),4)))
        print(g,len(parts))
        if g=='Hull Midbody':
            print('mid stations', sorted({z for _,a,b in parts for z in (a,b)}))
        if g=='Upper Screens' or g=='Shafts and Rudder':
            print(parts)
        if g=='Deck':
            for z in [-55.5,-52.,56.7,58.25]:
                print('deck crossing',z,[(i,a,b) for i,a,b in parts if a<z-.002<b-.004])
    for side,stations in [('fore',[56.7,58,60,62,64,66,68.27]),('aft',[-52,-55.5,-58.5,-60.7,-62.8,-64.24,-65.5,-66.7,-67.15])]:
        print(side)
        for z in stations:
            seg,ds,rim=top_cut(z)
            miny=seg[:,:,1].min()
            maxy=rim[1]
            ys=np.linspace(miny+1.e-5,maxy-.11,9)
            print(z,rim.round(3),miny.round(3),[(round(y,3),round(float(max(a)),3) if len(a) else None) for y in ys if (a:=cross_values(seg,1,y,0)) is not None])
