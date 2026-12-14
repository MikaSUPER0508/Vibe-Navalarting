import json
from survey_v34 import D, INPUT, geometry, load, meshes, np, raster, Image, ImageDraw, xml_xyz, native
from layout import normals


def points(t):
    return np.unique(np.round(t.reshape(-1,3),6),axis=0)


objs,_,tri,_=geometry()
cs=objs[2].components()
tree,p=load(INPUT)
stock=np.load(D/'stock.npz')
ww=meshes(p,stock)
with (D/'Placement.txt').open('w',encoding='utf-8') as out:
    for k in [1,2,3,14,16,21,22,31,38,39,42,61,62,66,67,74,75,76,78,79,83,84,85,86,87,90,91,92,104,
              108,110,111,113,115,117,122,125,150,151,152,163,170,191,198,206,212,219,220]:
        t=tri[cs[k]]
        v=points(t)
        print(k, np.array2string(v,precision=4,max_line_width=145,threshold=87),file=out)
        if k in (78,79):
            u,counts=np.unique(normals(t).round(3),axis=0,return_counts=True)
            print('normals',list(zip(counts,u)),file=out)
    for i in list(range(1464,1474))+list(range(1482,1487))+[148,152,153,1549]+list(range(1911,1929)):
        if i in ww:
            v=points(ww[i]); print('part',i,p[i].get('id'),v.min(0),v.max(0),file=out)
            if i in range(1482,1487):
                print(np.array2string(v,precision=4),file=out)
    for i,part in p.items():
        if part.get('id') in ('7','28','115'):
            print('small stock',i,part.get('id'),xml_xyz(part.find('position')),xml_xyz(part.find('rotation')),file=out)
    for k in (5,7,1245,318,537,540,541,979,1078,1246,1264,1422,1503,1504,278,282,306):
        if str(k) not in stock:
            continue
        v=points(stock[str(k)]);print('stock',k,v.min(0),v.max(0),file=out)

images=[]
codes=(None,537,540,541,1078,1246,1264,1503,1504,1502)
for code in codes:
    if code is None:
        t=tri[cs[62]]; axes=(0,1,2)
    else:
        t=stock[str(code)]; axes=(0,1,2) if np.ptp(t[:,:,0])>np.ptp(t[:,:,2]) else (2,1,0)
    t=t[:,:,axes].copy()
    t=(t-(t.max((0,1))+t.min((0,1)))*.5)/np.ptp(t.reshape(-1,3),axis=0)*[2.3,6.6,.3]
    im,_=raster(t,np.tile([156,170,175],(len(t),1)),[0,0,1],[0,0,0],[1.45,3.55],40)
    images.append((code,im))
canvas=Image.new('RGB',(610,630),'#18202b'); draw=ImageDraw.Draw(canvas)
for j,(code,im) in enumerate(images):
    x=(j%5)*122;y=(j//5)*315
    canvas.paste(im,(x,y+23));draw.text((x+10,y+5),str(code or 'OBJ'),fill='white')
canvas.save(D/'Davit_sections.png')
