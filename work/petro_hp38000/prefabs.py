from pathlib import Path
import sys, struct, json
d=Path(__file__).resolve().parent
sys.path[:0]=[str(d.parent/'petro_v25_detail/cached_deps'),str(d.parent/'petro_armor_box')]
import UnityPy
from survey import parse

_,parts=parse(d/'input.na')
wanted={q.get('id') for q in parts.values() if not q.get('isCustomPart')}
game=Path(r'D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')

def read_attr(raw):
    off=32
    def read(spec):
        nonlocal off
        value=struct.unpack_from('<'+spec,raw,off)
        off+=struct.calcsize('<'+spec)
        return value[0] if len(value)==1 else value
    def string():
        nonlocal off
        size=read('i')
        assert 0<=size<=len(raw)-off,(off,size)
        value=raw[off:off+size].decode('utf8')
        off+=(size+3)&~3
        return value
    attr,code=read('Ii')
    base,mod=string(),string()
    inv,april,density,volume,weight,hp,year,cls,weapon,deck,shine,armor,t,selft,maxhp,nation,physical=read('iiffffiiiiiifffii')
    return dict(code=code,base=base,mod=mod,density=density,volume=volume,weight=weight,
                hp=hp,cls=cls,armor=armor,physical=bool(physical))

def collect(env,out):
    for o in env.objects:
        if o.type.name!='ResourceManager': continue
        for n,ptr in o.read().m_Container:
            k=n.rsplit('/',1)[-1]
            if k not in wanted or k in out or not n.lower().startswith('parts/'):continue
            p=ptr.read()
            comps={}
            for item in p.m_Component:
                q=item.component
                if q and q.type.name=='MonoBehaviour':
                    rec=q.deref()
                    script=rec.read(check_read=False).m_Script.read().m_ClassName
                    comps[script]=rec
            if 'PartAttribute' not in comps:continue
            rec=comps['PartAttribute']
            out[k]=read_attr(rec.get_raw_data())
            out[k]['components']=sorted(comps)

out={}
env=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
collect(env,out)
del env
print('found regular',len(out),len(wanted),'missing',sorted(wanted-out.keys()),flush=True)
packs=(game/'mods/Weapon Collection/weapon collection.namod',
       game.parents[2]/'workshop/content/842780/2782055546/soviet radar set.namod',
       game.parents[2]/'workshop/content/842780/2818775621/soviet director set.namod')
for package in packs:
    if not package.exists():continue
    env=UnityPy.load(str(package))
    collect(env,out)
    # Older mod packs register prefabs by name.
    for o in env.objects:
        if o.type.name!='GameObject':continue
        n=o.peek_name()
        if n not in wanted or n in out:continue
        comps={}
        for data in o.read().m_Component:
            q=data.component
            if not q or q.type.name!='MonoBehaviour':continue
            rec=q.deref()
            name=rec.read(check_read=False).m_Script.read().m_ClassName
            comps[name]=rec
        if 'PartAttribute' in comps:
            out[n]=read_attr(comps['PartAttribute'].get_raw_data())
            out[n]['components']=sorted(comps)
    del env
print('found after mods',len(out),'missing',sorted(wanted-out.keys()),flush=True)
(d/'prefabs.json').write_text(json.dumps(out,indent=1),encoding='utf8')
for k in ['0','701','726','800','1669','1277','102','35419']:
    if k in out: print(k,out[k],flush=True)
