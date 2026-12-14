from basis import *
from study import T,OB,MAT
print('input',len(by),sha(D/'input.na'), 'added/removed',sorted(by.keys()-orig.keys()),sorted(orig.keys()-by.keys()))
for i,e in by.items():
    if (color(e)=='FF0000' and (i not in orig or color(orig[i])!='FF0000' or 'bulwark' in note(i))) or i in by.keys()-orig.keys() or (i in orig and note(i) and e.get('id') in ('701','0') and not same_geometry(orig[i],e)):
        print(i,e.get('id'),color(e),note(i),bbox(e))
print('red existing',[(i,e.get('id'),note(i)) for i,e in by.items() if color(e)=='FF0000' and i in orig and color(orig[i])=='FF0000'])
print('ref',[(i,e.get('id'),bbox(e)) for i,e in load(D/'example.na')[1].items()])
alt,ab=load(D/'altfater.na');print('alts',len(ab),[(g.get('name'),len(s)) for g,s in groups(alt)],Counter(e.get('id') for e in ab.values()).most_common(16))
print('source objs',[(o,len(T[OB==o])) for o in np.unique(OB) if any(t in o.lower() for t in ['stair','ladder','ladd','trap','gangw','steps','shod','lest'])][:90])
print('braces',P15['waves']['interior'][:6])
for f in P15['floors']:
 print('tier',f['y'],sum(i in by for i,k in f['base_finish']),sum(k in by for i,k in f['base_finish']))

