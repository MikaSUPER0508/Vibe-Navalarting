
from build_v12 import *
r=json.loads((D/'first.json').read_text('utf-8'))
for name, frame in [('hawse_1',make_frame([1.486,4.199,61.392],[-.169,-.505,.847])),('deck_1',make_frame([1.975,5.486,59.553],[-.05,1,-.071])),('stern',make_frame([0,1.787,-65.688],[0,-.434,-.901]))]:
    print(name)
    d=r['details']['cylinders'][name]
    v=local(np.array(d['wall_perimeter']),frame)
    if name=='hawse_1':
        print(v.round(3))
    else:print(v.min(0).round(3),v.max(0).round(3))

