from pathlib import Path
d=Path('../schlieffen_v52_3').resolve()
s=(d/'stock.py').read_text().replace('d=Path(__file__).resolve().parent','').replace('out[k]=read_attr(rec.get_raw_data())','''out[k]=[]
            for item in p.m_Component:
                q=item.component
                if q and q.type.name=='BoxCollider':
                    c=q.read()
                    out[k]=[[t.x,t.y,t.z] for t in (c.m_Center,c.m_Size)]
                    break''').replace("(d/'live_stock.json')","Path('boxes.json')")
exec(s.replace("out[k]['components']=sorted(comps)","").replace('sys.path[:0]','sys.path[len(sys.path):]'))


