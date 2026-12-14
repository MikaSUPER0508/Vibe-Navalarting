from collections import Counter
import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image,ImageDraw,ImageFont
import numpy as np

from rebuild import J_AFT,J_BOW,ANCHOR, unit
from sections import source_arrays, cut
from survey import PROJECT,WORK,ng,sha,xyz,bounds
from validate import FINAL,load,triangles,series
from inspect_custom_part import inspect_custom


DEST=PROJECT/'outputs/Schlieffen_V4'
FONT='C:/Windows/Fonts/segoeui.ttf'


def stock_mesh(e, cache):
    part=e.get('id')
    if 'v'+part not in cache:
        raise ValueError(f'Unresolved stock mesh {part}')
    v=np.asarray(cache['v'+part])*xyz(e,'scale',1)
    return v @ ng.rotation(e.find('rotation')).T + xyz(e,'position'),cache['f'+part]


def faces(ids, parts, models):
    ts=[];colors=[]
    for i in ids:
        v,f=models[i]; t=v[f]
        color=parts[i].find('color').get('hex')[:6]
        ts.append(t); colors.append(np.tile([int(color[k:k+2],16) for k in range(0,6,2)],(len(t),1)))
    return np.concatenate(ts),np.concatenate(colors)


def raster(t,colors,center,forward,right,size,scale,transparent=False):
    n=unit(np.asarray(forward,float)); x=unit(np.asarray(right,float)-n*np.dot(n,right)); y=np.cross(n,x)
    if y[1]<-1.e-8:
        x,y=-x,-y
    coords=(t-center) @ np.stack([x,y,n],axis=1)
    pix=coords[:,:,:2]*[scale,-scale]+np.asarray(size)*.5
    screen=(pix[:,:,0].max(1)>=0)&(pix[:,:,0].min(1)<size[0])&(pix[:,:,1].max(1)>=0)&(pix[:,:,1].min(1)<size[1])
    t,coords,pix,colors=t[screen],coords[screen],pix[screen],colors[screen]
    cross=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); a=np.linalg.norm(cross,axis=1)
    normal=cross/np.maximum(a[:,None],1.e-9)
    light=unit(np.array([.35,1,.40]));shade=.70+np.abs(normal @ light)*.42
    rgb=np.clip(colors*shade[:,None]+12,0,255).astype(int)
    width,height=size
    depth=np.full((height,width),-np.inf)
    pixels=np.empty((height,width,4 if transparent else 3),np.uint8)
    pixels[:]=(0,0,0,0) if transparent else (24,38,54)
    for p, zbuf, color in zip(pix,coords[:,:,2],rgb):
        left,top=np.maximum(np.floor(p.min(0)).astype(int),0)
        right,bottom=np.minimum(np.ceil(p.max(0)).astype(int)+1,size)
        if right<=left or bottom<=top:
            continue
        v,w=p[1:]-p[0]
        area=v[0]*w[1]-v[1]*w[0]
        if abs(area)<1.e-9:
            continue
        dx,dy=np.arange(left,right)[None,:]+.5-p[0,0],np.arange(top,bottom)[:,None]+.5-p[0,1]
        b=(dx*w[1]-dy*w[0])/area; c=(v[0]*dy-v[1]*dx)/area
        z=zbuf[0]+b*(zbuf[1]-zbuf[0])+c*(zbuf[2]-zbuf[0])
        target=depth[top:bottom,left:right]
        mask=(b>=-1.e-7)&(c>=-1.e-7)&(b+c<=1+1.e-7)&(z>target)
        target[mask]=z[mask]
        pixels[top:bottom,left:right][mask]=[int(q) for q in color]+([255] if transparent else [])
    return Image.fromarray(pixels)


def card(path, source, candidate, colors, rows):
    panel=Image.new('RGB',(1380,1084),'#101a26');draw=ImageDraw.Draw(panel)
    head=ImageFont.truetype(FONT,28); label=ImageFont.truetype(FONT,17)
    panel_name=path.stem.replace('_',' ').upper()
    draw.text((24,14),f'SCHLIEFFEN V4  /  {panel_name}',font=head,fill='#fff')
    draw.text((24,60),'OBJ ×15',font=label,fill='#5bd1d7');draw.text((701,60),'NAVALART',font=label,fill='#ffc478')
    for j,(n,center,view,right,scale) in enumerate(rows):
        y=94+j*326
        palette=np.tile([83,148,155],(len(source),1))
        for x,t,q in ((24,source,palette),(701,candidate,colors)):
            tile=raster(t,q,np.asarray(center),view,right,(654,284),scale)
            panel.paste(tile,(x,y+21));draw.text((x,y),n,font=label,fill='white')
    panel.save(path)


def crosscut_panel(file, parts, geom, build):
    head=ImageFont.truetype(FONT,26); label=ImageFont.truetype(FONT,16)
    img=Image.new('RGB',(1190,750),'#101a26');draw=ImageDraw.Draw(img)
    draw.text((26,16),'SCHLIEFFEN V4  /  HAWSE SECTIONS',font=head,fill='white')
    for row,(key,d) in enumerate(build['audit'].items()):
        a,b=np.asarray(d['centerline']);direction=unit(b-a);w=unit(np.cross(direction,[0,1,0]));h=np.cross(direction,w)
        y0=103+row*213
        for col,f in enumerate((.13,.48,.83)):
            center=a+(b-a)*f
            near=[]
            for i in parts:
                v,ff=geom[i]; loc=v-center
                if np.abs(loc).max(0).max()>15 or np.linalg.norm(loc.mean(0))>6:
                    continue
                t=(loc @ np.stack([w,h,direction],axis=1))[ff]
                near.extend(cut(t,2,0.))
            left=28+col*390;x0=left+180
            draw.rectangle((left,y0,left+359,y0+177),fill='#182636')
            draw.text((left+9,y0+8),f'{key}    station {f:.0%}',font=label,fill='white')
            for line in near:
                p=line[:,:2]*[125,-125]+[x0,y0+106]
                if np.all((p[:,0]>=left)&(p[:,0]<=left+359)&(p[:,1]>=y0+26)&(p[:,1]<y0+177)):
                    draw.line([tuple(x) for x in p],fill='#ffc478',width=2)
            draw.ellipse((x0-2,y0+104,x0+2,y0+108),fill='#50d4cc')
    img.save(file)


def custom(name, ids, parts, geom, direction):
    vertices=np.concatenate([geom[i][0] for i in ids]); origin=(vertices.min(0)+vertices.max(0))*.5
    root=ET.Element('root'); c=ET.SubElement(root,'customPart', author='Arkwright',description=name,Parts=str(len(ids)))
    result=[]
    for j,i in enumerate(ids,1):
        e=copy.deepcopy(parts[i]); e.set('instanceId',str(j))
        p=e.find('position')
        for axis,value in zip('xyz',np.asarray(xyz(e,'position'))-origin):
            p.set(axis,ng.fmt(value))
        c.append(e)
        main,_=ng.mesh(e);result.append(main)
        assert main[:4,2].mean()>main[4:,2].mean()
        assert ng.native701_sides(main)[2][0,2]>0 or np.cross(main[1]-main[0],main[2]-main[0])[2]>=0
    shape=np.concatenate(result);lo,hi=shape.min(0),shape.max(0)
    for label,values in (('Size',hi-lo),('Center',(lo+hi)*.5)):
        for axis,value in zip('XYZ',values):
            c.set(label+axis,ng.fmt(value))
    folder=DEST/name;folder.mkdir(exist_ok=True)
    path=folder/(name+'.napart'); ET.indent(root,space='  ');ET.ElementTree(root).write(path,encoding='utf-8')
    t=shape.reshape(-1,8,3)[:,ng.F].reshape(-1,3,3)
    raster(t,np.tile([111,119,124],(len(t),1)),np.zeros(3),[direction,.60,.54],[0,0,-direction],(512,512),42,True).save(folder/(name+'.png'))
    check=inspect_custom(path)
    assert check['passed'],check['errors']
    restored=np.concatenate(result)+origin
    error=float(np.linalg.norm(restored-vertices,axis=1).max())
    assert error<.001,error
    return dict(name=name,world_translation=origin.tolist(),forward=[0,0,1],world_round_trip_max_mm=error*1000,check=check)


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    parts,groups,geom=load(FINAL)
    cache=np.load(PROJECT/'work/petro_v14_full_audit_20261121/local_prefabs.npz')
    for i,m in geom.items():
        if m is None:
            geom[i]=stock_mesh(parts[i],cache)
    build=json.loads((WORK/'Build.json').read_text(encoding='utf8'))
    modules=[]
    for side,name in ((-1,'Schlieffen_V4_Hawse_Port'),(1,'Schlieffen_V4_Hawse_Starboard')):
        ids=[i for _,i in build['added']['Hawse'] if parts[i].get('id')=='701' and np.mean(geom[i][0][:,0])*side>0]
        modules.append(custom(name,ids,parts,geom,side))
    modules.append(custom('Schlieffen_V4_Hawse_Stern_Liner',build['audit']['hawse_stern']['ids'],parts,geom,-1))
    (DEST/'Module_Installation.json').write_text(json.dumps(modules,indent=2,ensure_ascii=False),encoding='utf8')
    candidate,colors=faces(parts,parts,geom)
    verts,objs,primary=source_arrays()
    bow=[t for t in primary['bow_1_0'] if t[:,:,2].min()>120 or t is primary['bow_1_0'][0]]
    aft=[t for t in primary['stern_25_0'] if t[:,:,2].min()<-120 or t is primary['stern_25_0'][0]]
    for (name,mat),ff in objs.items():
        mesh=verts[ff]
        if name.startswith(('gm969','gm970','gsb038_schlieffen_1944_bow_1_1')):
            (bow if mesh[:,:,2].mean()>0 else aft).append(mesh)
        elif name.endswith('stern_25_1'):
            aft.append(mesh)
    card(DEST/'Bow_Views.png',np.concatenate(bow),candidate,colors,[
          ('BOW QUARTER',[0,2,132],[1,.28,.75],[0,0,-1],21),
          ('WATERLINE AND STEM',[0,0,132],[1,0,0],[0,0,1],13),
          ('DECK EDGE',[0,8,132],[0,1,0],[0,0,1],24)])
    card(DEST/'Stern_Views.png',np.concatenate(aft),candidate,colors,[
          ('STERN QUARTER',[0,2,-130],[1,.26,-.80],[0,0,1],24),
          ('RUDDER AND RUN',[0,-2.5,-130],[1,.0,0],[0,0,1],22),
          ('AFTER DECK',[0,5,-128],[0,1,0],[0,0,1],25)])
    raster(candidate,colors,np.array([0,5.68,-135.12]),[0,1,0],[0,0,1],(980,520),128).save(DEST/'Stern_Deck_Closeup.png')
    upper=np.concatenate([verts[f] for (name,_),f in objs.items()
                          if name.startswith('gsb038_schlieffen_1944_')])
    card(DEST/'Forecastle_Review.png',upper,candidate,colors,[
          ('FORECASTLE PROFILE',[0,9,72],[1,0,0],[0,0,1],6.9),
          ('FORECASTLE DECK EDGE',[0,8,74],[0,1,0],[0,0,1],7.2),
          ('MIDSHIP SUPERSTRUCTURE SURVEY',[0,17,5],[1,0,0],[0,0,1],5.1)])
    crosscut_panel(DEST/'Hawse_Sections.png',parts,geom,build)
    print('modules',[(m['name'],m['check']['parts'],m['world_round_trip_max_mm']) for m in modules])
    return parts,geom


if __name__=='__main__':
    main()
