import json,sys,math
from pathlib import Path
import xml.etree.ElementTree as E
from zipfile import ZipFile
from collections import Counter,defaultdict
import numpy as np
from PIL import Image,ImageDraw
from rebuild_hull import D,BASE,OUT,REF,NAME,OLD,N,STATIONS,AFT,FORE,T,V,C,B
from survey import cut
from meshops import normal,unit
from check_joins import joint_samples,interior_frames
import verify as Q
Q.OUT=OUT

def basic(path):
    rt=E.parse(path)
    ps=rt.findall('./ship/part')
    gs={}
    for g in rt.findall('./ship/partGroups/group'):
        for i in g.get('ids').split(','):
            assert int(i) not in gs
            gs[int(i)]=g.get('name')
        assert int(g.get('primary')) in gs
    ids=[int(p.get('instanceId')) for p in ps]
    assert len(ids)==len(set(ids))==len(gs) and set(ids)==set(gs)
    vv=[];ff=[];tt=[];cc=[];gg=[];v701=[];all_ids=[]
    for p,i in zip(ps,ids):
        v,f=N.mesh(p)
        if p.get('rotation') is not None and all(float(p.find('rotation').get(k))==0 for k in 'xyz'):
            pos=np.array([float(p.find('position').get(k)) for k in 'xyz'])
            v=((v-pos).astype(np.float32)+pos.astype(np.float32)).astype(float)
        vol=N.volume(v,f)
        assert vol>0,(path.name,i,vol)
        if p.get('id')=='701':v701.append(v);all_ids.append(i)
        vv.append(v);ff.append(f)
        tr=v[f]
        tt.extend(tr);gg.extend([gs[i]]*len(tr))
        cc.extend([Q.color(p.find('color').get('hex'))]*len(tr))
    return np.array(tt),np.array(cc),np.array(gg),np.array(v701),np.array(all_ids),dict(counts=Counter(gs.values()),sha256=B.xmlsha(path))

def jac(v):
    from orientation import GRID
    qs=np.array([[a,b,c] for a in (.012,.26,.5,.74,.988) for b in (.012,.26,.5,.74,.988) for c in (.012,.5,.988)])
    r=np.where(GRID[None,:,:],qs[:,None,:],1-qs[:,None,:])
    grad=np.stack([np.prod(r[:,:,[(j+1)%3,(j+2)%3]],axis=-1)*(2*GRID[:,j]-1) for j in range(3)],axis=-1)
    return np.linalg.det(np.einsum('psa,xsb->pxab',v,grad)).min(1)

def raster(tri,cols,side,scale,lims):
    u,w,dep=side
    return Q.raster(tri,cols,u,w,lims,scale,dep)

def stack(a,b):
    img=Image.new('RGB',(a.width+b.width+12,max(a.height,b.height)),(23,30,41))
    img.paste(a,(0,0));img.paste(b,(a.width+12,0))
    return img

SIDE=([0,0,-1],[0,1,0],[1,0,0])
TOP=([0,0,1],[1,0,0],[0,1,0])
def angle(d):
    dep=unit(np.array(d))
    u=unit(np.cross([0,1,0],dep))
    w=np.cross(dep,u)
    return u,w,dep

def face_normals(tri):
    return unit(normal(tri))

def view_source():
    _,st,sc=Q.source_mesh()
    return st,sc

def main():
    manifest=json.loads((D/'manifest.json').read_text('utf8'))
    ht,hc,hg,hv,ids,hi=basic(OUT/NAME)
    oldt,oldc,oldg,*_=basic(OLD)
    src,scol=view_source()
    ovs=[basic(REF/n) for n in ('雷暴_上层建筑毛胚-.na','雷暴_烟囱.na')]
    all_t=np.concatenate([ht]+[r[0] for r in ovs]);all_c=np.concatenate([hc]+[r[1] for r in ovs])
    side,side_depth=raster(ht,hc,SIDE,13,(-69,68,-6.0,7))
    ss,sd=raster(src,scol,SIDE,13,(-69,68,-6.0,7))
    so,od=raster(oldt,oldc,SIDE,13,(-69,68,-6.0,7))
    allim,_=raster(all_t,all_c,angle([.83,.43,.37]),12,(-69,68,-20,29))
    Q.stacked([('船体重制 · 与现有上层建筑及双烟囱合装',allim),
               ('新船体侧视',side),('上一版船体侧视',so),('原 OBJ ×15 · 船体参考',ss)],'船体重制对照.png')
    zoom=[]
    for title,angles,dom,scale in [
        ('艉底与艉封口',angle([.88,-.34,-.36]),(38,65,1,14),33),
        ('艏柱与外飘',angle([.73,.37,.61]),(-56,-36,-21,-6),36),
        ('双舷锚窝 · 右舷',SIDE,(-64.8,-57.7,2.63,5.90),91),
        ('双舷锚窝 · 左舷',([0,0,-1],[0,1,0],[-1,0,0]),(-64.8,-57.7,2.63,5.90),91),
        ('甲板链口及同色凸缘',TOP,(57.7,66.,-2.9,2.9),70)]:
        a,ad=raster(src,scol,angles,scale,dom)
        b,bd=raster(ht,hc,angles,scale,dom)
        zoom.append((title+'｜左为 OBJ，右为重制存档',stack(a,b)))
    Q.stacked(zoom,'艏艉与锚区对照.png')
    fwd=hv[:,:4,2].mean(1)-hv[:,4:,2].mean(1)
    z_norm=normal(hv[:,N.F[:2]]).sum(1)[:,2]
    bad=np.flatnonzero((fwd<=0)|(z_norm<=0))
    faces=jac(hv)
    folded=np.flatnonzero(faces< -1e-8)
    print('orientation bad',ids[bad], 'fold',len(folded),ids[folded][:70],'min',faces.min())
    assert len(bad)==len(folded)==0
    snap=.001
    frames=interior_frames(hv[ids<=hi['counts']['船壳放样']],STATIONS,snap)
    joins=joint_samples(ht,hg,T,AFT,FORE,snap)
    rt=E.parse(OUT/NAME)
    parts={q.attrib['instanceId']:q for q in rt.findall('./ship/part')}
    for g in rt.findall('./ship/partGroups/group'):
        if g.attrib['name'] in ('甲板','甲板凸起'):
            assert {parts[i].find('color').get('hex') for i in g.attrib['ids'].split(',')}=={B.DECK}
    before=Q.stats(sd,od)
    after=Q.stats(sd,side_depth)
    payload={'sha256':hi['sha256'],'counts':hi['counts'],
              'combined_total':manifest['combined_total'],'orientation_701_count':len(ids),'min_abcd_forward_distance':float(fwd.min()),
              'orientation_fail':ids[bad].tolist(),'folds':ids[folded].tolist(),
              'snap_tolerance_m':snap,'regular_frames':frames,'end_joint_sections':joins,
              'source_side_depth_before':before,'source_side_depth_after':after,'game_import_verified':False}
    (D/'verification.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(payload,ensure_ascii=False,indent=2))

if __name__=='__main__': main()


