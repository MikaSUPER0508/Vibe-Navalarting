from pathlib import Path
d=Path('../schlieffen_v52_3').resolve()
s=(d/'modvol.py').read_text().replace('d=Path(__file__).resolve().parent','').replace("sys.path.insert(0,","sys.path.append(").replace("cols.append([c.m_Size.x,c.m_Size.y,c.m_Size.z])","cols.append([[v.x,v.y,v.z] for v in (c.m_Center,c.m_Size)])").replace("(d/'mods.json')","Path('modboxes.json')")
exec(s)
