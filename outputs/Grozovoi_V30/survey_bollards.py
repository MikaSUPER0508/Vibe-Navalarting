from build_v30 import *
from build_v27 import mesh_obj
from rails_v28 import exterior,seat_func
_, parts, g = R.read(BASE)
_, after, ga = R.read(MODEL)
gear = json.loads((D.parent/'Grozovoi_V27'/'Build.json').read_text('utf-8'))['gear']['items']
S.STOCK.update(__import__('build_v29').read_prefabs())
deck = V.cat(parts, g['Deck'])
for key,r in gear.items():
    if 'bollard' not in key: continue
    src=np.unique(mesh_obj(key).reshape(-1,3).round(6),axis=0)
    top=src[src[:,1]>(src[:,1].max()-.13)]
    zz=(src[:,2].min()+src[:,2].max())*.5
    center=lambda v:(v.min(0)+v.max(0))*.5
    fwd=center(top[top[:,2]>zz])-center(top[top[:,2]<zz])
    x,y,z=r['station']
    run=next(run for run in json.loads((D/'Build.json').read_text('utf-8'))['updated_runs'] if run['side']==np.sign(x))
    rail=np.array(run['nodes'])
    xx=np.interp(z,rail[:,2],rail[:,0])
    dx=abs(xx-x)
    print(key,r,'ids:',[(i,parts[i].get('id'),parts[i].find('color').get('hex')) for i in r['parts']])
    print('OBJ twins',center(top[top[:,2]<zz]), center(top[top[:,2]>zz]),'az',np.degrees(np.arctan2(fwd[0],fwd[2])),
          'rail at source', xx, 'gaps', dx, 'edge',seat_func(deck,np.sign(x),0)(z)[0])

