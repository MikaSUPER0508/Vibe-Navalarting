from base import *
from study import T,OB,MAT,split_components
from collections import Counter
from survey import same_geometry
print('waves') 
for w in report['waves']:
    i=w['wing'];print(i,record(by[i]),record(pre[i]))
print('current walls',Counter(s for i,s in tags.items() if s.startswith('bulwark') and int(i) in by))
print('latest tags',Counter(tags.values()).most_common(100))
for z in [0,-22.5]:
    mask=(abs(T[:,:,0]).max(1)<2.8)&(abs(T[:,:,2]-z).max(1)<4.6)&(T[:,:,1].min(1)>18.65)&(T[:,:,1].max(1)<25)
    ix=np.flatnonzero(mask)
    print('FUNNEL',z,Counter(zip(OB[ix],np.char.substr(MAT[ix],0,4))) if hasattr(np.char,'substr') else Counter((o,m[:4]) for o,m in zip(OB[ix],MAT[ix])))
    for k in split_components(T[ix])[:30]:
        t=T[ix[k]];v=np.unique(t.reshape(-1,3),axis=0);print('C',len(k),v.min(0).round(2),v.max(0).round(2),MAT[ix[k[0]]][:4])
    np.savez_compressed(WD/f'hood{int(z)}.npz',faces=ix,tri=T[ix])
oldfloor=load(P/'candidate.na')[1]
last=load(AUD/'input.na')[1]
for f in report['floors']:
    y=f['y'];ids=[i for s in f['pieces'] for i in s['new'] if i in by]
    changed=[i for i in ids if not same_geometry(last[i],by[i])]
    print('floor changed',y,changed,'example',record(by[ids[0]]))
print('source handling',report['sources']['historical_obj'])
print('openings',json.loads((WD.parent/'petro_v12_openings_fair_20261121/build.json').read_text('utf8'))['opening_panels'])
print('rail kinds',Counter((r['kind'],r.get('rail_height')) for r in guide if r['instanceId'] in by and by[r['instanceId']].get('id')=='0'))
for i in [15666,15675,15870,15968,16108,657,658,659,504,527,110,330,104,72,498,520]:
    print('ref',i,ET.tostring(by[i],encoding='unicode')[:220],np.round(ng.mesh(by[i])[0],3).tolist())

