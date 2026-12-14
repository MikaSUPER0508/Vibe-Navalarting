from pathlib import Path
from functools import lru_cache
import json, struct,sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'asset_deps'))
import UnityPy
sys.path.insert(0,str(D.parent/'native_catalog'))
from scan import e,rm,attr,behavior,inspect,measure

def raw_numbers(ob):
    data=ob.get_raw_data()
    return [(i,round(struct.unpack_from('<f',data,i)[0],6),struct.unpack_from('<i',data,i)[0]) for i in range(28,len(data)-3,4)]

def main():
    target={45,48,49,106,115,99,100,101,102,1032,701}
    rows={}
    for name, obj in rm:
        if name not in {f'parts/{i}' for i in target}: continue
        nodes=inspect(obj.read()); result=measure(nodes)
        data={}
        for go, cs, _, _, active in nodes:
            for ob in cs:
                if ob.type.name!='MonoBehaviour':continue
                kind=behavior(ob)
                if go==nodes[0][0] and kind=='PartAttribute':
                    data[kind]=attr(ob)
                if kind in ('Part_Fin','Part_Engine','Part_Propeller','Part_Rudder','Part_SubTank','VertexEditHull') or 'PhysicalProperties' in kind:
                    data[kind]=raw_numbers(ob)
        print(name,result['lo'],result['hi'],result['boxes'],data,flush=True)
        rows[name.rsplit('/',1)[1]]={'bounds':result,'fields':data}
    (D/'modules.json').write_text(json.dumps(rows,indent=2),encoding='utf8')

if __name__=='__main__':main()
