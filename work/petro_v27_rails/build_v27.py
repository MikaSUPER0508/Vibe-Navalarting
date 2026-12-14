from panels_v27 import *
from copy import deepcopy
from itertools import pairwise
from math import ceil
from collections import Counter,defaultdict
from build_v25 import splice,fmt,set_vec,native_points
from build_v26 import world

EXPECTED='c507a056e2345c92abdbe94575fac923675e2d706a61e24f40ee79c4b0fd531d'
COLOR='6F7275'
REAR_Y=24.3355
LOW_HEIGHT=.70
BRIDGE_FOOT=.016
BRIDGE_HEIGHT=1.029
RAIL_MODELS={'800':'808','801':'809','802':'810'}

def intersects(a,b):
    lo=b.min((0,1));hi=b.max((0,1))
    a=a[np.all(a.min(1)<=hi+1e-6,axis=1)&np.all(a.max(1)>=lo-1e-6,axis=1)]
    for triangle in a:
        for p,q in zip(triangle,np.roll(triangle,-1,axis=0)):
            d=q-p
            if np.linalg.norm(d)<1e-8:continue
            t=ng.ray_hits(p,d,b)
            if np.any((t>1e-5)&(t<np.linalg.norm(d)-1e-5)):return True
    return False

def main():
    assert fp(C)==fp(LIVE)==EXPECTED
    _,ship,cur,groups=read_parts(C)
    assert len(cur)==6276
    assert all(cur[i].get('id')=='701' for i in range(16852,16860))
    assert 18780 not in cur and 212 in cur
    edits,added={},{}
    discarded=set()
    categories=defaultdict(list)
    groups_added=defaultdict(list)
    sample_lines=[]
    base=max(cur)+1
    def iid():return base+len(added)
    def add(p,zone):
        key=int(p.get('instanceId'))
        assert key==iid()
        added[key]=p
        categories[zone].append(key)
        for k in ('4','9'):groups_added[k].append(key)
    def edit(p,zone):
        i=int(p.get('instanceId'))
        edits[i]=p
        categories[zone].append(i)
    def native(a,b,y,zone):
        d=b-a
        length=np.linalg.norm(d)
        nominal,kind=min((t for t in [(1,'800'),(2,'801'),(3,'802')] if .42<=length/t[0]<=1.25),key=lambda t:abs(np.log(length/t[0])))
        scale=length/nominal
        assert .42<=scale<=1.25
        p=deepcopy(cur[16300])
        p.set('id',kind)
        p.set('instanceId',str(iid()))
        set_vec(p,'position',world((a+b)/2,y-BRIDGE_FOOT))
        set_vec(p,'rotation',[0,np.degrees(np.arctan2(*d))%360,0])
        set_vec(p,'scale',[1,(BRIDGE_HEIGHT+BRIDGE_FOOT)/1.05,scale])
        add(p,zone)
    def round_part(a,b,r,zone,box=False):
        p=ng.make_round_hull(iid(),a,r,b,r,COLOR,0,5,False,8)
        if box:p.find('data').attrib.update(upCurve='0',downCurve='0')
        add(p,zone)
    def place(path,y,zone,source_rail):
        path=np.asarray(path,float)
        floor=actual_floor(y)
        segments=list(pairwise(path))
        regular=[np.linalg.norm(b-a)>=.42 for a,b in segments]
        for j,(a,b) in enumerate(segments):
            delta=np.linalg.norm(b-a)
            loc=np.linspace(a,b,max(4,ceil(delta/.020)))
            valid=in_plan(loc,floor,eps=.001)
            assert valid.all(),(zone,j,'center',loc[~valid].tolist())
            if regular[j]:
                native(a,b,y,zone)
            else:
                # Match the three horizontal rows of 800–802 left at the landings.
                for h in (.3323,.6657,.999):
                    round_part(world(a,y+h),world(b,y+h),.013,zone)
            sample_lines.append((zone,y,a.tolist(),b.tolist()))
        for j,a in enumerate(path):
            has_post=((j>0 and regular[j-1]) or (j<len(regular) and regular[j]) or
                      (j==0 and source_rail is not None))
            if not has_post:
                round_part(world(a,y-BRIDGE_FOOT),world(a,y+BRIDGE_HEIGHT),.018,zone,box=True)
        for i in categories[zone]:
            v,f=load_mesh(added[i],stock)
            good=in_plan(v[:,[0,2]],floor,eps=.004)
            assert np.all(good),(zone,i,'deck',v[~good].round(5).tolist()[:6])
            assert np.isfinite(v).all()
            if added[i].get('id')=='0':assert ng.volume(v,f)>0,i

    # Reuse the present perimeter footprint. Replace ordinary modules with the
    # two-bar low models. The existing custom end pieces get matching heights.
    aft='aft_070m'
    keep_low={18756,18773}
    keep_high={18758,18775}
    short_posts={18754,18755,18771,18772}
    discarded.update((18757,18774))
    for i in green:
        if i in discarded:continue
        p=deepcopy(cur[i])
        k=p.get('id')
        if k in RAIL_MODELS:
            p.set('id',RAIL_MODELS[k])
            s=vec(p,'scale')
            s[1]=(REAR_Y+LOW_HEIGHT-vec(p)[1])/.7
            set_vec(p,'scale',s)
        elif i in short_posts:
            base_y=REAR_Y-.005
            c=vec(p)
            c[1]=(base_y+REAR_Y+LOW_HEIGHT)/2
            set_vec(p,'position',c)
            p.find('data').set('length',fmt(REAR_Y+LOW_HEIGHT-base_y))
        elif i in keep_low or i in keep_high:
            c=vec(p)
            c[1]=REAR_Y-.005+(.30 if i in keep_low else .65)*(.705/.7)
            set_vec(p,'position',c)
            e=p.find('data')
            for key in ('height','frontWidth','backWidth'):e.set(key,'0.024')
        else:
            raise AssertionError(i)
        edit(p,aft)
    deck=np.concatenate([tris_at(load_mesh(cur[i],stock)[0][load_mesh(cur[i],stock)[1]],REAR_Y) for i in range(16852,16860)])
    peak=0
    for p in edits.values():
        v,f=load_mesh(p,stock)
        peak=max(peak,float(v[:,1].max()))
        assert in_plan(v[:,[0,2]],deck,eps=.004).all()
    assert abs(peak-(REAR_Y+LOW_HEIGHT))<2e-6

    for s,j in ((-1,16300),(1,16301)):
        endpoint=max(native_points(cur[j],1.5),key=lambda p:p[2])[[0,2]]
        first=np.asarray([endpoint,[s*3.061,6.126],[s*4.444,6.046],[s*4.720,6.090],
                          [s*4.944,6.226],[s*5.090,6.441],[s*5.163,6.659]])
        place(first,10.8355,f'bridge_searchlight_{s}',j)
        second=np.array([[2.03,6.15],[3.676,6.147],[3.882,6.188],[4.153,6.369],
                         [4.318,6.619],[4.35,6.668]])*[s,1]
        place(second,15.3355,f'bridge_upper_{s}',None)

    strikes=[]
    for key,zone in [(i,z) for z,ids in categories.items() if z!=aft for i in ids]:
        v,f=load_mesh(added[key],stock)
        checks=[i for i,t in mcur.items() if cur[i].get('id')=='318' or i in
                (15558,15555,15637,15642,1316,1318)]
        for i in checks:
            t=mcur[i]
            if np.any(t.min((0,1))>v.max(0)) or np.any(t.max((0,1))<v.min(0)):continue
            vtri=v[f]
            if intersects(vtri,t) or intersects(t,vtri):strikes.append((zone,key,i))
    assert not strikes,strikes
    raw=splice(C.read_bytes(),edits,discarded,added,groups_added,ship)
    trial=D/'candidate.na';trial.write_bytes(raw)
    _,_,final,fg=read_parts(trial)
    assert set(final)==(set(cur)-discarded)|set(added)
    assert {i for i in cur.keys()&final.keys() if signature(cur[i])!=signature(final[i])}==set(edits)
    assert all(fg[k]==(ids-discarded)|set(groups_added[k]) for k,ids in groups.items())
    assert fp(C)==fp(LIVE)==EXPECTED
    OUT.write_bytes(raw)
    stat={'base_sha':fp(C),'sha':fp(OUT),'parts_before':len(cur),'parts_after':len(final),
          'added':len(added),'changed':sorted(edits),'removed':sorted(discarded),
          'zones':dict(categories),'routes':sample_lines,'height_aft':round(peak-REAR_Y,6)}
    (D/'verify.json').write_text(json.dumps(stat,indent=2),encoding='utf-8')
    print({k:v for k,v in stat.items() if k not in ('zones','routes')},flush=True)
    for n,view in enumerate([(-1,.64,-.72),(-1,.52,.63)]):
        im,_=projection(final,[-6.35,8.75,3.5],[.12,18.9,11.6],view,[-2.68,13.5,6.9],930,900,93,stock)
        im.save(D/f'after{n}.jpg',quality=92)
    im,_=projection(final,loA,hiA,(-.44,1,-.34),[0,24.38,-18.27],945,620,75,stock)
    im.save(D/'aft_after.jpg',quality=90)
if __name__=='__main__':main()



