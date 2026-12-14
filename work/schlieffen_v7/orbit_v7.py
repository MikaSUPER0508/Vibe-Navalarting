import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from survey_v7 import HERE
from check_v6 import resolved
from mesh_patch import clip, triangles
from render_v7 import OUTPUT, FONT


def unit(vector):
    return np.array(vector)/np.linalg.norm(vector)


def view_axes(normal):
    forward=unit(normal)
    right=unit(np.cross([0.,1.,0.],forward))
    up=np.cross(forward,right)
    return forward,right,up


def local_mesh(stage, fit, catalog, meshes):
    muzzle=np.mean(fit['circular_mouth']['endpoints_m'],axis=0)
    exit=np.mean(fit['circular_deck_rim']['endpoints_m'],axis=0)
    a=np.minimum(muzzle,exit)-[5.1,3.9,6.25]
    b=np.maximum(muzzle,exit)+[5.1,3.1,6.25]
    stock={fit[x]['instance']:k+1 for k,x in enumerate(('pipe','circular_mouth','circular_deck_rim'))}
    faces=[];colors=[];kinds=[]
    for i,geometry in meshes.items():
        if geometry is None:
            continue
        v,f=geometry; t=v[f]
        keep=np.all(t.max(axis=1)>=a,axis=1)&np.all(t.min(axis=1)<=b,axis=1)
        if not keep.any():
            continue
        c=catalog[i].find('color').get('hex')[:6]
        rgb=[int(c[j:j+2],16) for j in (0,2,4)]
        faces.extend(t[keep]);colors.extend([rgb]*int(keep.sum()));kinds.extend([stock.get(i,0)]*int(keep.sum()))
    index=stage if stage=='Stern' else 'BowR' if stage.endswith('R') else 'BowL'
    outward=unit(-np.diff(fit['circular_mouth']['endpoints_m'],axis=0)[0])
    return dict(stage=index,mouth=muzzle.tolist(),deck=exit.tolist(),
                start=float(np.arctan2(outward[0],outward[2])), front=float(np.arcsin(outward[1])),
                t=np.round(faces,5),c=np.array(colors),k=np.array(kinds))


def cutaway(data):
    x=(data['mouth'][0]+data['deck'][0])*.5
    sign=1 if data['stage']=='BowL' else -1
    exposed=[]; colors=[]; tags=[]
    for t,c,k in zip(data['t'],data['c'],data['k']):
        if k or ((t[:,0]-x)*sign>=0).all():
            mesh=[t]
        elif ((t[:,0]-x)*sign<0).all():
            continue
        else:
            mesh=list(triangles([clip(t,0,x,sign)]))
        exposed.extend(mesh); colors.extend([c]*len(mesh)); tags.extend([k]*len(mesh))
    return dict(data,t=np.array(exposed),c=np.array(colors),k=np.array(tags))


def orbit_raster(data,target,theta,pitch,distance,*,section=False,highlight=False,size=(414,338)):
    n=[np.cos(pitch)*np.sin(theta),np.sin(pitch),np.cos(pitch)*np.cos(theta)]
    front,right,up=view_axes(n)
    t,c,k=data['t'],data['c'],data['k']; rel=t-target
    mask=np.max(np.linalg.norm(rel,axis=2),axis=1)>1.e-6
    t,c,k,rel=t[mask],c[mask],k[mask],rel[mask]
    camera=rel@np.stack([right,up,front],axis=1)
    z=distance-camera[:,:,2];visible=(z>.25).all(axis=1)
    t,c,k,camera,z=t[visible],c[visible],k[visible],camera[visible],z[visible]
    z=1./z
    width,height=size;pos=camera[:,:,:2]*z[...,None]*[height*.98,-height*.98]+[width*.5,height*.51]
    valid=(pos[:,:,0].max(1)>=0)&(pos[:,:,0].min(1)<width)&(pos[:,:,1].max(1)>=0)&(pos[:,:,1].min(1)<height)
    t,c,k,pos,z=t[valid],c[valid],k[valid],pos[valid],z[valid]
    normals=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);norm=np.linalg.norm(normals,axis=1)
    lum=(normals@unit([.33,.83,.49]))/np.maximum(1.e-14,norm)
    shades=.68+.36*np.abs(lum)
    if highlight:
        c[k==1]=[91,164,172];c[k==2]=[61,141,151];c[k==3]=[104,174,176]
    palette=np.clip(c*shades[:,None]+9.,0,255).astype(np.uint8)
    out=np.full((height,width,3),[17,27,38],np.uint8);depth=np.full((height,width),-np.inf)
    for q,d,rgb in zip(pos,z,palette):
        low=np.maximum(np.floor(q.min(0)).astype(int),0);high=np.minimum(np.ceil(q.max(0)).astype(int)+1,size)
        x,y=low;X,Y=high
        if x>=X or y>=Y:
            continue
        u,v=q[1]-q[0],q[2]-q[0];area=u[0]*v[1]-v[0]*u[1]
        if abs(area)<1.e-8:
            continue
        Xs=np.arange(x,X)[None,:]+.5-q[0,0];Ys=np.arange(y,Y)[:,None]+.5-q[0,1]
        b=(Xs*v[1]-Ys*v[0])/area;c=(u[0]*Ys-u[1]*Xs)/area
        D=d[0]+b*(d[1]-d[0])+c*(d[2]-d[0]);tile=depth[y:Y,x:X]
        fill=(b>=-1.e-7)&(c>=-1.e-7)&(b+c<=1.+1.e-7)&(D>tile)
        np.copyto(tile,D,where=fill);out[y:Y,x:X][fill]=rgb
    return Image.fromarray(out)


def main():
    build=json.loads((HERE/'Build.json').read_text(encoding='utf8'))
    path=HERE/build['filename'];p,g,m=resolved(path,True)
    sections=[local_mesh(stage,fit,p,m) for stage,fit in build['regions'].items()]
    cuts=[cutaway(region) for region in sections]
    html=Path(__file__).with_name('orbit_view.html').read_text(encoding='utf8')
    package=json.dumps([z|{k:z[k].tolist() for k in ('t','c','k')} for z in sections],separators=(',',':'))
    (OUTPUT/'Schlieffen_V7_3D.html').write_text(html.replace('/*MODEL*/[]',package).replace('MODEL_SHA',build['candidate']),encoding='utf8')
    clip_frames=[];checkpoints=[]
    font=ImageFont.truetype(FONT,17);headline=ImageFont.truetype(FONT,27)
    names=('STARBOARD','PORT','STERN')
    for ix,angle in enumerate(np.linspace(0,2*np.pi,36,endpoint=False)):
        art=Image.new('RGB',(1282,752),'#101b28');d=ImageDraw.Draw(art)
        d.text((19,13),'SCHLIEFFEN V7 / PERSPECTIVE ORBIT',fill='white',font=headline)
        for j,(region,title) in enumerate(zip(sections,names)):
            c=np.array(region['mouth']);e=np.array(region['deck']); x=12+424*j
            az=region['start']+.81*np.sin(angle);h=region['front']+.29*(.5-.5*np.cos(angle))
            art.paste(orbit_raster(region,c,az,h,4.25 if j<2 else 3.25),(x,68))
            art.paste(orbit_raster(cuts[j],(c+e)/2,az,.67+h*.36,6.9,section=True,highlight=True),(x,410))
            d.text((x+6,48),title,fill='#d4e7ea',font=font)
            d.text((x+6,408),'CUTAWAY  /  PIPE AND RIMS',fill='#d4e7ea',font=font)
        if ix in (2,8,14,20,26,32):
            checkpoints.append(art.resize((641,376)))
        clip_frames.append(art.resize((1024,600)))
    check=Image.new('RGB',(1282,1128),'#101b28')
    for i,frame in enumerate(checkpoints):
        check.paste(frame,(641*(i%2),376*(i//2)))
    check.save(OUTPUT/'Orbit_Inspected.png')
    clip_frames[0].save(OUTPUT/'Hawse_Orbit.gif',save_all=True,append_images=clip_frames[1:],duration=95,loop=0)


if __name__=='__main__':
    main()
