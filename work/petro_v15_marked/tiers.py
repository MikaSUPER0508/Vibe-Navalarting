from base import *
from shapely.geometry import MultiPoint
opening=json.loads((WD.parent/'petro_v12_openings_fair_20261121/build.json').read_text('utf8'))['opening_panels']
for s in report['floors']:
 y=s['y'];ids=[i for p in s['pieces'] for i in p['new'] if i in by];ids+=sum([opening[str(i)]['additional_ids'] for i in ids if str(i) in opening],[])
 floor=with_closed_seams(union_all([flat_top(by[i],y) for i in ids if i in by]))
 print(y,[(round(p.area,1),np.round(p.bounds,2).tolist(),len(p.exterior.coords)) for p in polygon_parts(floor,.01)])
print('source extra wall ends',[(q['y'],len(q['solid_wall_end_parts']),q['solid_wall_end_parts'][:1]) for q in report['upper_rails']])
for w in [110,504,527]:
 p=by[w]
 print('all pieces wave',w)
 bb=bounds(p)
 for i,e in by.items():
    x,y,z=vec(e,'position')
    if e.get('id') in ('701','6') and i<1400 and bb[0,2]-1.1<z<bb[1,2] and x<-.2 and bb[0,1]-.3<y<bb[1,1]+.1:
        print(i,e.get('id'),np.round([x,y,z],1))

