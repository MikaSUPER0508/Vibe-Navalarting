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
            if n not in {'parts/1454','parts/1513','parts/546','parts/1505','parts/1662','parts/1549'}:continue
            print(n,p.m_PathID)
            for comp in p.read().m_Component:
                o=comp.component.deref()
                if o.type.name!='MonoBehaviour': print(o.type.name);continue
                h=o.parse_as_object(check_read=False);s=h.m_Script.read()
                print(o.path_id,s.m_ClassName, o.get_raw_data()[32:])
                try:
                    print(o.read_typetree())
                except Exception as ex:
                    pass




