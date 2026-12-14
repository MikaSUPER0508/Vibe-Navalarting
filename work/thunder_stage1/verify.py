from collections import Counter
from pathlib import Path
import json, math
import xml.etree.ElementTree as E
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from build import D, OUT, N, V, C, DECK, HULL, IRON, RIMS, ANCHOR_L, ANCHOR_R, HULL_KEYS, faces, label_hull, top_faces, xmlsha
from meshops import compact,normal,unit

def color(s):
    return [int(s[j:j+2],16) for j in (0,2,4)]

def raster(tri,colors,u,w,lim,scale,depth=None):
    u=np.array(u,float);w=np.array(w,float)
    dep=np.cross(u,w) if depth is None else np.array(depth)
    a,b,c,d=lim
    nx,ny=round((b-a)*scale),round((d-c)*scale)
    depthmap=np.full((ny,nx),-np.inf)
    canvas=np.full((ny,nx,3),[23,30,41],dtype=np.uint8)
    pp=np.stack(((tri@u-a)*scale,(d-tri@w)*scale),axis=-1)
    zz=tri@dep
    n=unit(normal(tri))
    lit=.70+.26*abs(n@np.array([.67,.71,.218]))
    rgb=np.clip(np.asarray(colors)*lit[:,None]+8,0,255).astype(np.uint8)
    for xy,z,col in zip(pp,zz,rgb):
        px0,py0=np.maximum(0,np.floor(xy.min(0)).astype(int))
        px1,py1=np.minimum([nx,ny],np.ceil(xy.max(0)).astype(int))
        if px1<=px0 or py1<=py0: continue
        o=xy[0];i,j=xy[1:]-o
        det=i[0]*j[1]-i[1]*j[0]
        if abs(det)<1e-9: continue
        x=np.arange(px0,px1)[None,:]+.5-o[0]
        y=np.arange(py0,py1)[:,None]+.5-o[1]
        s=(x*j[1]-y*j[0])/det
        t=(y*i[0]-x*i[1])/det
        dd=z[0]+s*(z[1]-z[0])+t*(z[2]-z[0])
        target=depthmap[py0:py1,px0:px1]
        m=(s>=-1e-7)&(t>=-1e-7)&(s+t<=1+1e-7)&(dd>target)
        target[m]=dd[m]
        canvas[py0:py1,px0:px1][m]=col
    return Image.fromarray(canvas),depthmap

def stacked(items,filename):
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',20)
    width=max(im.width for _,im in items)+40
    height=sum(50+im.height for _,im in items)+16
    result=Image.new('RGB',(width,height),(23,30,41))
    d=ImageDraw.Draw(result);y=12
    for title,im in items:
        d.text((20,y),title,fill=(226,234,242),font=font)
        result.paste(im,((width-im.width)//2,y+30))
        y+=im.height+50
    result.save(OUT/filename)

def decode(file,metas):
    ship=E.parse(file).getroot().find('ship')
    parts=ship.findall('part')
    ids=[int(p.get('instanceId')) for p in parts]
    assert len(ids)==len(set(ids))==len(metas)
    seen=set();groups={};group_colors={}
    for g in ship.findall('./partGroups/group'):
        members={int(i) for i in g.get('ids').split(',')}
        assert int(g.get('primary')) in members and members.issubset(ids)
        assert not seen&members
        seen.update(members);groups[g.get('name')]=len(members)
        group_colors[g.get('name')]=sorted({parts[i-1].find('color').get('hex') for i in members})
    assert len(seen)==len(ids)
    t=[];cols=[];tags=[];volume=[]
    outer=[]
    for p,metadata in zip(parts,metas):
        v,f=N.mesh(p)
        vol=N.volume(v,f)
        assert vol>0
        volume.append(vol)
        t.extend(v[f])
        cols.extend([color(p.find('color').get('hex'))]*len(f))
        tags.extend([metadata['group']]*len(f))
        if p.get('id')=='701':
            outer.extend(v[f[:2]])
    t=np.array(t)
    info={'pieces':len(ids),'counts_by_type':Counter(p.get('id') for p in parts),'group_counts':groups,'group_colors':group_colors,
          'bounds':[t.min((0,1)).tolist(),t.max((0,1)).tolist()],'minimum_native_piece_volume':min(volume),'sha256':xmlsha(file)}
    return t,np.array(cols),np.array(tags),info,np.asarray(outer)

def source_mesh():
    src_faces=faces(HULL_KEYS)[:,::-1]
    p,f,_=compact(V,src_faces)
    labels=label_hull(p,f)
    geom=p[f]
    cols=[color(DECK if l=='甲板' else HULL) for l in labels]
    rims=V[faces(RIMS)]
    rims=rims[top_faces(rims)]
    anchors=V[faces([f'bow{i}' for i in ANCHOR_L+ANCHOR_R])]
    sonar=V[C['bow15']]
    ts=np.concatenate([geom,rims,anchors,sonar])
    cs=np.concatenate([cols,[color(DECK)]*len(rims),[color(IRON)]*len(anchors),[color(HULL)]*len(sonar)])
    return geom,ts,cs

def stats(a,b,limits=None,scale=1):
    ok=np.isfinite(a)&np.isfinite(b)
    e=abs(a[ok]-b[ok])
    return {'rays_in_both':int(ok.sum()),'depth_percentiles_m':dict(zip(['50','95','99','max'],np.percentile(e,[50,95,99,100]).round(6).tolist())),
            'mask_difference_pixels':int((np.isfinite(a)^np.isfinite(b)).sum()),
            'native_visible_pixels':int(np.isfinite(b).sum())}

def main():
    meta=json.loads((D/'pieces.json').read_text('utf8'))
    hull='雷暴_船体.na';upper='雷暴_上层建筑毛胚-.na'
    ht,hc,hg,hi,hf=decode(OUT/hull,meta[hull])
    ut,uc,ug,ui,uf=decode(OUT/upper,meta[upper])
    assert hi['pieces']+ui['pieces']<=2000
    assert hi['group_colors']['甲板']==hi['group_colors']['甲板凸起']==[DECK]
    raw,st,sc=source_mesh()
    whole=np.concatenate([ht,ut]);colors=np.concatenate([hc,uc])
    pred={}
    v1=[0,0,-1]; v2=[0,1,0]
    def look(t,c,limits,scale=9,u=v1,w=v2,dep=None):
        return raster(t,c,u,w,limits,scale,dep)
    side=(-69,68,-6.15,26)
    ims=[]
    im,hd=look(ht,hc,(-69,68,-6.15,7.3),10)
    s,sd=look(st,sc,(-69,68,-6.15,7.3),10)
    pred['side_full_profile']=stats(sd,hd)
    view,_=look(whole,colors,side,10)
    view_top,_=look(whole,colors,(-68,69,-9,9),10,[0,0,1],[1,0,0])
    stacked([('雷暴第一阶段 · 船体与上层建筑合装',view),('合装俯视 · 主甲板和凸缘同色',view_top),('独立船体 · 原生零件读回',im)],'合装与甲板.png')
    zo=(-65.1,-57,2.65,6.03)
    bow=np.concatenate([raw,V[faces([f'bow{i}' for i in ANCHOR_L+ANCHOR_R])]])
    bowcolors=[color(HULL)]*len(raw)+[color(IRON)]*(len(bow)-len(raw))
    subset=np.isin(hg,['船体外壳','舷侧锚窝','甲板','左舷铁锚','右舷铁锚'])
    bare=np.isin(hg,['船体外壳','舷侧锚窝','甲板'])
    bowviews=[]
    for sign,name in [(1,'右舷'),(-1,'左舷')]:
        src,s1=look(bow,bowcolors,zo,87,dep=(sign,0,0))
        dst,d1=look(ht[subset],hc[subset],zo,87,dep=(sign,0,0))
        pred[name+'_with_anchor']=stats(s1,d1)
        src2,s2=look(raw,[color(HULL)]*len(raw),zo,87,dep=(sign,0,0))
        dst2,d2=look(ht[bare],hc[bare],zo,87,dep=(sign,0,0))
        pred[name+'_recess_only']=stats(s2,d2)
        panels=Image.new('RGB',(src.width+dst.width+16,src.height),(23,30,41))
        panels.paste(src,(0,0));panels.paste(dst,(src.width+16,0))
        bowviews.append((name+'｜左侧为 OBJ ×15，右侧为 .na',panels))
        if sign==1:
            barep=Image.new('RGB',panels.size,(23,30,41))
            barep.paste(src2,(0,0));barep.paste(dst2,(src2.width+16,0))
    bowviews.append(('右舷锚窝剖去铁锚后｜左侧为 OBJ ×15，右侧为 .na',barep))
    stacked(bowviews,'锚窝与铁锚对照.png')
    zo_top=(57.9,63.7,-2.9,2.9)
    top_s,ts=look(raw,[color(DECK)]*len(raw),zo_top,110,[0,0,1],[1,0,0])
    top_d,td=look(ht[bare],hc[bare],zo_top,110,[0,0,1],[1,0,0])
    pred['deck_hawse_layout_without_anchors']=stats(ts,td)
    stacked([('原 OBJ · 甲板开口',top_s),('原生存档 · 甲板开口，暂隐藏铁锚',top_d)],'甲板锚链开口对照.png')
    report={'hull':hi,'upper':ui,'total':hi['pieces']+ui['pieces'],
            'depth_raster_comparison':pred,'game_import_verified':False}
    (D/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()

