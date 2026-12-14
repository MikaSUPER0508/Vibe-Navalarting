from collections import defaultdict,Counter
from study import D, REF, T, MAT, OB, split_components
import numpy as np
import json

def inventory():
    records=[]
    h=T[:,:,1]
    for material in sorted(np.unique(MAT[np.char.startswith(OB,'rsc043_')])):
        ids=np.flatnonzero((MAT==material)&np.char.startswith(OB,'rsc043_')&(h.min(1)>3.7))
        for sub in split_components(T[ids]):
            ids2=ids[sub]
            a=T[ids2].reshape(-1,3);lo=a.min(0);hi=a.max(0);dx,dy,dz=hi-lo
            if dy<.21 and max(dx,dz)>.4 and len(sub)>=2:
                style='bars'
            elif max(dx,dz)<.18 and .55<dy<1.55 and len(sub)>=4:
                style='post'
            else:
                continue
            records.append(dict(material=str(material),style=style,min=lo.tolist(),max=hi.tolist(),
                                center=((lo+hi)/2).tolist(),count=len(sub),faces=ids2.tolist()))
    return records

def main():
    rows=inventory()
    print('found',Counter((q['material'][:4],q['style']) for q in rows))
    floors=[6.3255,8.5755,10.188,10.8255,13.0755,15.3255,16.4625,17.5755,22.0755,24.3255,28.8255,30.75,33.1395]
    for y in floors:
        rr=[q for q in rows if ((q['style']=='post' and abs(q['min'][1]-y)<.09) or (q['style']=='bars' and .21<q['center'][1]-y<1.45))
             and abs(q['center'][0])<9.5 and -45<q['center'][2]<24.12]
        print('y',y,len(rr),Counter((q['style'],round(q['center'][1]-y,2),q['material'][:4]) for q in rr))
        for q in rr:
            if q['style']=='bars':
                print('   band',q['count'],np.round(q['min'],3),np.round(q['max'],3),q['material'][:4])
    (D/'rail_obj_candidates.json').write_text(json.dumps(rows,indent=2),'utf8')

if __name__=='__main__':
    main()
