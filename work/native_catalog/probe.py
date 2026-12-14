import UnityPy,sys,collections
from pathlib import Path
g=Path(r'D:\STEAM\steamapps\common\NavalArt\NavalArt_Data')
e=UnityPy.load(str(g/'globalgamemanagers'),str(g/'resources.assets'))
for ob in e.objects:
    if ob.type.name=='ResourceManager':
        rows=ob.read().m_Container
        print(len(rows),collections.Counter(n.split('/')[0] for n,p in rows).most_common(25))
        print([(n,p.m_PathID) for n,p in rows if n.startswith(('configs/','parts/'))][:45])
        if not any(n=='parts/0' for n,p in rows): continue
        for n,p in rows:
            if n not in {'parts/0','parts/7','parts/10','parts/12','parts/1669'}:continue
            print(n,p.m_PathID)
            for comp in p.read().m_Component:
                o=comp.component.deref()
                if o.type.name!='MonoBehaviour': print(o.type.name);continue
                h=o.parse_as_object(check_read=False);s=h.m_Script.read()
                print(o.path_id,s.m_ClassName); print([(i, int.from_bytes(o.get_raw_data()[i:i+4],'little',signed=True)) for i in range(24,min(200,len(o.get_raw_data())),4)])
                try:
                    print(o.read_typetree())
                except Exception as ex:
                    print(type(ex).__name__,str(ex)[:200],o.get_raw_data()[:150].hex(' '))



