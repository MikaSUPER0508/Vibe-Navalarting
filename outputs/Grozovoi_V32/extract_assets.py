from pathlib import Path
import json
import sys
import struct
import xml.etree.ElementTree as ET
import numpy as np
D=Path(__file__).resolve().parent
WORK=D.parents[1]/'work'
sys.path[:0]=[str(WORK/'petro_v14_full_audit_20261121'),
                str(WORK/'petro_v25_detail'/'cached_deps')]
from read_prefabs import GAME,UnityPy,find_records,read_meshes

def mods_and_stock():
    kinds={p.get('id') for p in ET.parse(D/'input_live_V31_Livery_Compact.na').findall('ship/part')}
    kinds.update(str(i) for i in range(800,816))
    bundle=GAME/'mods/Weapon Collection/weapon collection.namod'
    mod=UnityPy.load(str(bundle))
    wanted={'35205','35419'}
    records=find_records(mod,wanted)
    assert set(records)==wanted
    env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
    stock=find_records(env,kinds-wanted)
    assert kinds-wanted==set(stock)
    data,coverage,errors={},{},{}
    read_meshes({k:v for k,v in (stock | records).items() if k not in ('0','701')},data,coverage,errors)
    result={}
    for key,go in (stock | records).items():
        parts=[(q.type.name,q.deref()) for r in go.m_Component for q in [r.component] if q]
        if key in wanted:
            box=next(q.read() for ty,q in parts if ty=='BoxCollider')
            attr=next(q for ty,q in parts if ty=='MonoBehaviour'
                      and q.read(check_read=False).m_Script.read().m_ClassName=='PartAttributeProxy')
            try:
                typetree=attr.parse_as_dict(check_read=False)
            except Exception as e:
                typetree={'error':str(e),'raw':attr.get_raw_data().hex()}
            result[key]={'proxy':typetree,'box':list(map(float,[box.m_Size.x,box.m_Size.y,box.m_Size.z]))}
        else:
            attr=next(q for ty,q in parts if ty=='MonoBehaviour'
                      and q.read(check_read=False).m_Script.read().m_ClassName=='PartAttribute')
            raw=attr.get_raw_data()
            offset=36
            code=struct.unpack_from('<i',raw,offset)[0]
            offset+=4
            for _ in range(2):
                length=struct.unpack_from('<I',raw,offset)[0]
                offset=(offset+4+length+3)&~3
            inv,apr,den,vol,weight,hp,year,cls,wp,dk,shine,armor=struct.unpack_from('<ii4f6i',raw,offset)
            result[key]={'density':den,'volume':vol,'weight':weight,'class':cls,'armor':armor,'code':code}
        print(key,result[key],flush=True)
    print('mesh coverage',coverage,errors,flush=True)
    np.savez_compressed(D/'Native_Meshes.npz',**data)
    (D/'Prefab_Stats.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':mods_and_stock()


