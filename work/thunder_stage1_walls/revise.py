from collections import Counter
from pathlib import Path
import hashlib,json,shutil,sys
from zipfile import ZipFile

D=Path(__file__).resolve().parent
BASE=D.parent/'thunder_stage1'
sys.path.append(str(BASE))
import build as B
from build import Ship,HULL,DECK,DARK,C,V,xmlsha
from upper import rod_from_source
from flats import panels,fixed_profile,clip_above
from section_shapes import slice_poly
from meshops import normal,unit
import numpy as np

OUT=D.parents[1]/'outputs'/'雷暴_第一阶段_修订'
OUT.mkdir(parents=True,exist_ok=True)
B.OUT=OUT
HULL_FILE='雷暴_船体.na'
UPPER_FILE='雷暴_上层建筑毛胚-.na'
FUNNEL_FILE='雷暴_烟囱.na'
BASE_ZIP=D.parents[1]/'outputs'/'雷暴_第一阶段.zip'
BASE_NAMES={'hull':HULL_FILE,'upper':UPPER_FILE,'funnels':FUNNEL_FILE}
FUNNEL_KEYS=[('前烟囱','midfront3'),('后烟囱','midback3')]

def original_hull():
    with ZipFile(BASE_ZIP) as z:
        original=z.read(HULL_FILE)
        meta=json.loads(z.read('续作/work/thunder_stage1/pieces.json'))
    current=BASE.parents[1]/'outputs'/'雷暴_第一阶段'/HULL_FILE
    if current.read_bytes()!=original:
        raise ValueError('The baseline hull and checkpoint disagree')
    p=OUT/HULL_FILE
    p.write_bytes(original)
    B.meta[HULL_FILE]=meta[HULL_FILE]
    return p

def make_upper():
    ship=Ship(UPPER_FILE.removesuffix('.na'),'第一阶段修订，OBJ ×15，平直墙面及原有退台；烟囱另存')
    records=[]
    def tier(group,key,sample,base,roof,minimum=.4,coated=True,tol=.012):
        t=V[C[key]]
        profiles=[p for p in slice_poly(t,sample) if p.area>=minimum]
        if not profiles:
            raise ValueError((key,sample,'No closed profiles'))
        start=ship.next_id
        fixed_profile(ship,profiles,base,roof,group,key,DECK if coated and roof-base<.23 else HULL,DECK if coated and roof-base>=.23 else None,tol)
        records.append({'method':'same_footprint_vertical_prism','group':group,'source':key,
                        'section_y':sample,'y':[base,roof],'first_id':start,'last_id':ship.next_id-1})
    def src_panels(group,key,thick,area,hole=0.,filter_=None):
        t=V[C[key]][:,::-1]
        if filter_ is not None:t=t[filter_(t)]
        records.extend(panels(ship,t,group,key,HULL,DECK,thick,area,hole))

    bridge='前部舰桥'
    tier(bridge,'midfront0',5.10,3.561,5.985)
    tier(bridge,'midfront0',6.80,5.985,7.880)
    tier(bridge,'midfront0',9.03,7.880,10.295)
    tier(bridge,'midfront0',10.404,10.295,10.495,tol=.027)
    def outside_screen(group,center,low,front_section):
        t=V[C['midfront0']][:,::-1]
        n=unit(normal(t)); h=t.mean(1)
        radial=h-np.asarray(center)
        straight=np.abs(n[:,1])<.055
        outward=np.einsum('ij,ij->i',radial[:,[0,2]],n[:,[0,2]])>.04
        wide=h[:,2]>24.55
        region=wide if front_section else ~wide
        src=clip_above(t[straight&outward&region],low)
        records.extend(panels(ship,src,group,'midfront0',HULL,DECK,.025,.10))

    # Restore the open forward platform and both straight, source-shaped screens.
    t=V[C['midfront0']]
    overhang=max((p for p in slice_poly(t,7.83) if p.bounds[1]>24.5),key=lambda p:p.area)
    core=max(slice_poly(t,6.80),key=lambda p:p.area)
    fixed_profile(ship,[overhang.difference(core)],7.765,7.880,bridge,'midfront0',DECK,tol=.023)
    outside_screen(bridge,[0,8.4,28.1],7.880,True)
    outside_screen(bridge,[0,11.4,21.6],10.495,False)

    def outer_windscreen(t):
        n=unit(normal(t))
        radial=t.mean(1)-[0,12.35,21.61]
        return (np.einsum('ij,ij->i',radial[:,[0,2]],n[:,[0,2]])>.04)|(n[:,1]>.93)
    src_panels(bridge,'midfront5',.024,.10,filter_=outer_windscreen)
    src_panels(bridge,'midfront118',.063,.36)
    tier('前桅及平台','midfront2',15.775,15.740,15.792,1.0,tol=.032)
    src_panels('前桅及平台','midfront2',.08,.19,
               filter_=lambda t:(np.abs(unit(normal(t))[:,1])<.93)&(t[:,:,1].min(1)<15.735))

    aft='后部甲板室'
    tier(aft,'midback1',4.0,3.56,5.801)
    tier(aft,'midback1',5.949,5.801,5.953,.30,tol=.028)
    tier(aft,'midback1',6.30,5.953,7.034,.65,False,.009)
    tier(aft,'midback103',7.0,5.950,8.235,tol=.027)
    center='中央外伸平台'
    tier(center,'midback90',4.40,3.437,5.901,coated=False)
    tier(center,'midback2',5.94,5.845,6.003,10.0)
    tier(center,'midback2',6.38,6.003,6.789,2.0)
    tier(center,'midback101',7.0,6.789,8.039,1.0,False)
    for key in ('midback74','midback75','midback76','midback77'):
        src_panels(center,key,.045,.13)
    src_panels('首尾甲板结构','stern12',.07,.23)
    src_panels('首尾甲板结构','bow1',.032,.28,.01)
    for key in ('midfront436','midback278','midback290','midback291'):
        rod_from_source(ship,V[C[key]],key,'桅杆主体',HULL)
    for key in ('bow34','midfront98','stern41','midback65','midback66'):
        B.capstan(ship,key,'设备基座',HULL)
    return ship,records


def make_funnels():
    from funnels import build_funnel
    ship=Ship(FUNNEL_FILE.removesuffix('.na'),'雷暴独立烟囱，OBJ ×15，前后烟囱各自编组，保留原位装配坐标')
    records=[]
    for group,key in FUNNEL_KEYS:
        before=ship.next_id
        model=build_funnel(ship,V[C[key]],group,key,HULL,DARK)
        model.update(group=group,first_id=before,last_id=ship.next_id-1)
        records.append(model)
        print(key,'pieces',ship.next_id-before,flush=True)
    return ship,records


def main():
    upper,wall_data=make_upper()
    funnels,funnel_data=make_funnels()
    hull=original_hull()
    info=[(hull,len(B.meta[HULL_FILE])),(upper.finish(),len(upper.metadata)),(funnels.finish(),len(funnels.metadata))]
    total=sum(n for p,n in info)
    print('TOTAL',total,flush=True)
    if total>2000:
        raise ValueError(f'Combined budget exceeded: {total}')
    (D/'pieces.json').write_text(json.dumps(B.meta,ensure_ascii=False,indent=2),encoding='utf8')
    (D/'planes.json').write_text(json.dumps({'upper':wall_data,'funnels':funnel_data},ensure_ascii=False,indent=2),encoding='utf8')
    (D/'manifest.json').write_text(json.dumps({'source_sha256':xmlsha(BASE/'雷暴.obj'),'scale':15,
        'parts':{p.name:{'count':n,'sha256':xmlsha(p)} for p,n in info},'total':total},ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    main()






