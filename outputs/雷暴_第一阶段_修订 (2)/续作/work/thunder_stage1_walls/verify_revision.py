import json,math,sys
import xml.etree.ElementTree as E
import numpy as np
from PIL import Image
import revise as R
from revise import B,V,C,OUT,D
import verify as Q
from meshops import normal,unit
from build import N
Q.OUT=OUT
dark=[23,30,41]

def rgb(name):
    return Q.color(name)

def side_by_side(ims):
    pad=14
    image=Image.new('RGB',(sum(i.width for i in ims)+pad*(len(ims)-1),max(i.height for i in ims)),tuple(dark))
    x=0
    for im in ims:
        image.paste(im,(x,0))
        x+=im.width+pad
    return image

def colored(t,col):
    return np.tile(rgb(col),(len(t),1))

def native_views(tri,col,limit,scale,axis):
    U=np.array(axis[0]);W=np.array(axis[1])
    return Q.raster(tri,col,U,W,limit,scale)

def geometry_validation(meta,plans):
    grid=np.array([[1,1,1],[0,1,1],[1,0,1],[0,0,1],[1,1,0],[0,1,0],[1,0,0],[0,0,0]])
    checks=np.array([[a,b,c] for a in (.01,.25,.5,.75,.99) for b in (.01,.25,.5,.75,.99) for c in (.01,.5,.99)])
    basis=np.where(grid[None,:,:],checks[:,None,:],1-checks[:,None,:])
    deriv=np.stack([np.prod(basis[:,:,[(j+1)%3,(j+2)%3]],axis=-1)*(2*grid[:,j]-1) for j in range(3)],axis=-1)
    output={}
    for name in R.BASE_NAMES.values():
        parts=E.parse(OUT/name).findall('./ship/part')
        xyz={int(e.attrib['instanceId']):N.mesh(e)[0] for e in parts if e.get('id')=='701'}
        data=np.array(list(xyz.values()))
        j=np.linalg.det(np.einsum('psa,xsb->pxab',data,deriv))
        invalid=np.flatnonzero(j.min(1)<-1e-8)
        if len(invalid):
            raise ValueError((name,[(list(xyz)[i],float(j[i].min())) for i in invalid]))
        assert len(parts)==len(meta[name])
        output[name]={'native_701_checked':len(xyz),'orientation_samples_per_piece':len(checks),'minimum_jacobian_sample':float(j.min())}
        if name!=R.UPPER_FILE:
            continue
        drift=[]
        for row in plans['upper']:
            if row.get('method')!='same_footprint_vertical_prism':
                continue
            for i in range(row['first_id'],row['last_id']+1):
                v=xyz[i]
                drift.append(float(np.max(np.abs((v[:4]-v[4:])[:,[0,2]]))))
        assert max(drift)<1e-6
        output[name].update(vertical_prisms_checked=len(drift),wall_upper_to_lower_horizontal_drift_m=max(drift))
    return output

def main():
    meta=json.loads((D/'pieces.json').read_text('utf8'))
    plans=json.loads((D/'planes.json').read_text('utf8'))
    geo=geometry_validation(meta,plans)
    decoded={k:Q.decode(OUT/name,meta[name]) for k,name in R.BASE_NAMES.items()}
    hi,ui,fi=[decoded[k][3] for k in decoded]
    assert hi['pieces']+ui['pieces']+fi['pieces']<=2000
    whole=np.concatenate([decoded[k][0] for k in decoded])
    all_colors=np.concatenate([decoded[k][1] for k in decoded])
    hull_ref=R.BASE.parents[1]/'outputs'/'雷暴_第一阶段'/R.HULL_FILE
    assert hull_ref.read_bytes()==(OUT/R.HULL_FILE).read_bytes()
    side=[[0,0,-1],[0,1,0]]
    top=[[0,0,1],[1,0,0]]
    eye=unit(np.array([.8,.48,.4]))
    u=unit(np.cross([0,1,0],eye))
    w=np.cross(eye,u)
    whole_side,_=native_views(whole,all_colors,(-69,68,-6,26),10,side)
    whole_3d,_=native_views(whole,all_colors,(-65,66,-22,26),10,[u,w])
    Q.stacked([('修订后 · 船体、直墙上层建筑与双烟囱合装',whole_side),
               ('合装斜视 · 甲板退台与烟囱安装位置',whole_3d)],'合装预览.png')
    ut,uc,ug=decoded['upper'][:3]
    sections=[('前部舰桥',['midfront0','midfront118','midfront5','midfront2'],['前部舰桥','前桅及平台'],(-40,-4,3.2,16.2)),
              ('后部甲板室',['midback1','midback103'],['后部甲板室'],(17,40,3.2,8.75))]
    views=[]
    upper_differences={}
    for label,keys,groups,lim in sections:
        t=V[np.concatenate([C[k] for k in keys])]
        cols=colored(t,B.HULL)
        mask=np.isin(ug,groups)
        ref,refdepth=native_views(t,cols,lim,23,side)
        act,actdepth=native_views(ut[mask],uc[mask],lim,23,side)
        views.append((label+'｜左侧原 OBJ ×15，右侧修订存档',side_by_side([ref,act])))
        upper_differences[label]=Q.stats(refdepth,actdepth)
    Q.stacked(views,'平直墙面对照.png')
    f,fcols,fg=decoded['funnels'][:3]
    pics=[]
    funnel_metrics={}
    for label,key in R.FUNNEL_KEYS:
        r=V[C[key]]
        f1=f[fg==label];cols=fcols[fg==label]
        z0,z1=r[:,:,2].min()-.22,r[:,:,2].max()+.22
        y0,y1=r[:,:,1].min()-.22,r[:,:,1].max()+.22
        rside,rsd=native_views(r,colored(r,B.HULL),(-z1,-z0,y0,y1),70,side)
        sside,ssd=native_views(f1,cols,(-z1,-z0,y0,y1),70,side)
        rtop,rtd=native_views(r,colored(r,B.HULL),(z0,z1,-1.95,1.95),70,top)
        stop,std=native_views(f1,cols,(z0,z1,-1.95,1.95),70,top)
        is_floor=np.isclose(std,8.49,atol=.00001)
        assert is_floor.sum()>10000
        funnel_metrics[label]={'side_visible_depth':Q.stats(rsd,ssd),'open_to_recessed_floor_m2':float(is_floor.sum()/70**2)}
        pics.append((label+'侧视｜左侧原 OBJ ×15，右侧独立存档',side_by_side([rside,sside])))
        pics.append((label+'俯视｜左侧原 OBJ ×15，右侧独立存档',side_by_side([rtop,stop])))
    Q.stacked(pics,'烟囱对照.png')
    report={'pieces':{k:decoded[k][3] for k in decoded},'total':hi['pieces']+ui['pieces']+fi['pieces'],
            'game_import_verified':False,'hull_identical_to_baseline':True,
            'readback':geo,'upper_side_visible_depth':upper_differences,'funnels':funnel_metrics}
    (D/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()


