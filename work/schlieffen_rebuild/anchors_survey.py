from survey_rebuild import ROOT, GAME, source_arrays, np
import xml.etree.ElementTree as ET


def inspect(path):
    parts=ET.parse(path).findall('./ship/part')
    r=[]
    for e in parts:
        if e.get('id') not in ('84','893','894','1194','1549','1662','1663'):
            continue
        def values(tag):
            return None if e.find(tag) is None else e.find(tag).attrib
        r.append((e.get('instanceId'),e.get('id'),values('position'),values('rotation'),values('scale'),values('color')))
    print(path.name,r)


if __name__=='__main__':
    for p in (ROOT/'OUTPUT/Grozovoi_V52/Grozovoi_V52.na',GAME/'施里芬_船体阶段1_V5.na',
              ROOT/'work/schlieffen_v5/施里芬_船体阶段1_V5.na'):
        inspect(p)
    v,o,_=source_arrays()
    for (name,material),f in o.items():
        if name.startswith(('gm969_','gm970_')):
            w=v[f].reshape(-1,3)
            print(name,len(f),w.min(0).round(4).tolist(),w.max(0).round(4).tolist())
    cached=np.load(ROOT/'work/petro_v14_full_audit_20261121/local_prefabs.npz')
    print([k for k in cached.files if '894' in k or '1194' in k]);
    for i in (894,1194):
        u=cached[f'v{i}'];print(i,u.min(0),u.max(0),len(u));print(np.quantile(u,[.05,.5,.95],axis=0))
