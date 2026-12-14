from pathlib import Path
import sys
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V30'))
from build_v30 import R,S,N,V,ET,np,json,native_meshes
from survey_v28 import T,meta
from funnels_v28 import RAKE,SLOPE
PETRO=T.PETRO
BASE=D/'input_live_V30.na'
p28=json.loads((D.parent/'Grozovoi_V28'/'Build.json').read_text('utf-8'))
_,pref,pg=R.read(PETRO)
_,live,lg=R.read(BASE)
print('source',len(pref),S.digest(PETRO),'target',len(live),S.digest(BASE))
pgof={i:g for g,ids in pg.items() for i in ids}
ref=[32292,32293,32312,32315,32316]
def points(e):
    v,f=N.mesh(e)
    if len(v)!=48: return None
    a,b=v[:24].mean(0),v[24:].mean(0)
    return np.array([a,b])
def xyz(p,tag='position'):
    return np.array([float(p.find(tag).get(c)) for c in 'xyz'])
def show(i,p,group=''):
    a=points(p)
    print(i,group, p.find('color').get('hex'),'param',','.join(f'{float(p.find("data").get(k)):.5g}' for k in
          ('frontWidth','backWidth','height','length')), 'pos',xyz(p).round(4).tolist(),
          'ends',a.round(4).tolist() if a is not None else '-')
for i in ref:
    show(i,pref[i],pgof.get(i,''))
print('groups',sorted((k,len(v)) for k,v in pg.items()))
zz=sorted([xyz(pref[i])[2] for i in ref]); yy=sorted([xyz(pref[i])[1] for i in ref])
for i,e in pref.items():
    if e.get('id')!='0':
        continue
    data=e.find('data')
    if data is None:
        continue
    x,y,z=xyz(e)
    if abs(x)<6 and 17<y<32 and min(abs(z-k) for k in zz)<33 and (
            float(data.get('frontWidth')) <.31 and float(data.get('backWidth')) <.31
            and float(data.get('height'))<.32 and float(data.get('length'))>.35):
        show(i,e,pgof.get(i,''))
print('live:')
for name,row in p28['funnels']['fittings'].items():
    print(name,row['cowl_axis_at_y6'],'wall and floor',len(row['funnel_wall_ids']),row['recess_floor'],'baffles',row['baffles'])
    for i in row['bars']: show(i,live[i])
    vs=V.cat(live,row['funnel_wall_ids'])
    print('cowl extent',vs.min((0,1)),vs.max((0,1)))

