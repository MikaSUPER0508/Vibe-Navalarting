
from build_v33 import *
from PIL import Image,ImageDraw,ImageFont
import review_v8 as W

PNG=D/"Grozovoi_V33_Wing_Shields.png"
BG=(24,33,43)

def scene(q):
    tris,colors=[],[]
    lo,hi=np.array([-6.,9.,9.]),np.array([6.,18.,22.])
    for e in q.values():
        if e.get("id") not in ("0","701"):
            continue
        v,f=N.mesh(e)
        if np.any(v.min(0)>hi) or np.any(v.max(0)<lo):
            continue
        t=v[f]
        tris.extend(t)
        color=W.B.preview.color(e.find("color").get("hex"))
        colors.extend([color]*len(f))
    return np.array(tris),np.array(colors)


def reference(side):
    names=["midfront15","midfront16","midfront118","midfront2","midfront0","midfront4","midfront8","midfront9"]
    tables=[V.source(key) for key in names]
    colors=[[99,130,149] if key==("midfront16" if side==1 else "midfront15") else [83,95,105] for key in names]
    return np.concatenate(tables),np.concatenate([np.tile(col,(len(t),1)) for col,t in zip(colors,tables)])


def render():
    _,old,_=R.read(BASE)
    _,new,_=R.read(OUT)
    s0,s1=scene(old),scene(new)
    labels=[
        ("Port bridge wing", -1, [-.93,.70,.27],[-2.0,13.13,16.4],[2.95,1.60]),
        ("Starboard bridge wing",1,[.96,.63,.24],[2.0,13.13,16.45],[2.95,1.60]),
        ("Flared lip and deck seam",1,[.90,.16,.46],[2.61,13.29,16.75],[1.85,1.05])]
    heads=("OBJ x15","V32 marked input","V33")
    width=450
    font=ImageFont.truetype("C:/Windows/Fonts/arial.ttf",19)
    big=ImageFont.truetype("C:/Windows/Fonts/arial.ttf",24)
    panels=[]
    for label,side,eye,center,extent in labels:
        q=[reference(side),s0,s1]
        ims=[]
        for s in q:
            im,d=W.raster(s,W.view(eye,center,extent),145)
            arr=np.asarray(im).copy()
            arr[~np.isfinite(d)]=[181,196,207]
            im=Image.fromarray(arr)
            ims.append(im.resize((width,round(width*im.height/im.width)),Image.Resampling.LANCZOS))
        h=ims[0].height
        block=Image.new("RGB",(width*3+14,h+30),BG)
        pen=ImageDraw.Draw(block)
        for i,im in enumerate(ims):
            x=i*(width+7)
            pen.text((x+6,2),heads[i]+" / "+label,font=font,fill="white")
            block.paste(im,(x,30))
        panels.append(block)
    result=Image.new("RGB",(panels[0].width+24,52+sum(p.height+9 for p in panels)),BG)
    ImageDraw.Draw(result).text((12,13),"Grozovoi V33  /  Bridge wing shields",font=big,fill="white")
    y=48
    for block in panels:
        result.paste(block,(12,y));y+=block.height+9
    result.save(PNG,optimize=True)
    info={"sha256":S.digest(OUT),"input_sha256":S.digest(BASE),"image":PNG.name,
          "image_sha256":S.digest(PNG),"omitted_mesh_types":["everything except 0 and 701"],"views":[l[0] for l in labels]}
    (D/"Preview.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
    print(PNG,flush=True)

if __name__=="__main__":render()

