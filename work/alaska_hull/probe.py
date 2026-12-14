from collections import Counter
from source import D, np, read_source
from study import Image, ImageDraw, raster

objs,_=read_source()
o=objs[2]
t=o.vertices[o.faces]
idx=np.sort(o.components()[0])
deck=objs[5]
print("Deck component control points")
for i in (0,3,5,7,23,24):
    a=np.unique(deck.vertices[deck.faces[deck.components()[i]]].reshape(-1,3),axis=0)
    print(i, sorted(Counter(a[:,1].round(3)).items()), sorted(Counter(a[:,2].round(3)).items()))
    print(a[np.lexsort((a[:,0],a[:,2]))].round(3).tolist())

print("Positive shell runs with height greater than expected deck")
for a,b in [(0,58),(58,755),(755,930),(1084,1100),(1337,1972),(1972,2020),(2091,2151),(7821,7853)]:
    for i in range(a,b):
        if i not in set(idx): continue
        q=t[i]
        n=np.cross(q[1]-q[0],q[2]-q[0]); n=n/max(np.linalg.norm(n),1e-12)
        if a in (58,1337) and not (q[:,1].max() > 6 and (q[:,2].mean()>0 or i<58) and q[:,1].max() > 10.3):
            continue
        if a in (755,1972) and (q[:,1].min()>9.2 and q[:,1].max()>10.6):
            continue
        print(i,q.min(0).round(2),q.max(0).round(2),n.round(2))

def views(ids,name):
    refs=np.concatenate([deck.vertices[deck.faces[deck.components()[i]]] for i in (0,3,5,7,23,24)])
    labels=(ids//40)+1
    colors=np.random.default_rng(12).integers(55,245,size=(400,3))[labels]
    tris=np.concatenate([t[ids],refs])
    colors=np.concatenate([colors,np.tile([149,155,167],(len(refs),1))])
    configs=[('side',[1,0,0],[0,1.3,0],[110,17],6),('top',[0,1,0],[0,0,0],[110,14],6),
             ('bow',[1,.48,.8],[0,3,81],[36,17],9),('stern',[1,.48,-.8],[0,2,-83],[36,17],9),
             ('midship',[1,.53,.55],[0,8,-12],[51,14],8)]
    out=Image.new("RGB",(1320,1000),"#18202b")
    dr=ImageDraw.Draw(out)
    y=0
    for j,(label,eye,center,half,px) in enumerate(configs):
        im,_=raster(tris,colors,eye,center,half,px)
        x=648 if j==3 else 0
        yy=y if j!=3 else y-im.height-24
        dr.text((x+8,yy+5),label,fill='white')
        out.paste(im,(x,yy+24))
        if j!=3:y+=im.height+24
    out.crop((0,0,1320,y)).save(D/name)


first=idx[((idx>=58)&(idx<=754))|((idx>=1337)&(idx<=1971))]
views(first,"hull_runs.png")
