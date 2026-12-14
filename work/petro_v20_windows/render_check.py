from assemble_v20 import *
from PIL import Image

def main():
    t,col,ids=native_mesh(OUT)
    specs=json.loads((HERE/'verification.json').read_text(encoding='utf-8'))['features']
    views=[
        ('forward',(0,.025,1),[0,15,15],95),
        ('starboard',(1,.045,.10),[0,15,12.9],101),
        ('port',(-1,.045,.10),[0,15,12.9],101),
        ('three_quarter',(.72,.045,.81),[.6,15.5,14.6],115),
        ('reverse',(-.72,.045,.81),[-.6,15.5,14.6],115),
        ('aft_starboard',(1,.015,-.32),[0,14.8,12.5],102),
        ('aft_port',(-1,.015,-.32),[0,14.8,12.5],102),
    ]
    visible=Counter()
    framepx=Counter()
    for name,v,c,s in views:
        im,buf=render(t,col,ids,(1290,1770),v,np.array(c),s)
        nor=np.asarray(v)/np.linalg.norm(v)
        seen,count=np.unique(buf,return_counts=True)
        count_by_id=dict(zip(seen,count))
        for spec in specs:
            glass,frame=spec['glass'],spec['frame']
            facing=np.asarray(spec['normal'])@nor
            if facing>.40:
                visible[glass]=max(visible[glass],count_by_id.get(glass,0))
                framepx[frame]=max(framepx[frame],count_by_id.get(frame,0))
        im.thumbnail((800,1100))
        im.save(HERE/f'v20_{name}.png')
    minimum=min(visible.values())
    min_frame=min(framepx.values())
    print('Smallest best-view glass and frame coverage',minimum,min_frame)
    print('Any obscured:',[(q['reference'],visible[q['glass']],framepx[q['frame']]) for q in specs if visible[q['glass']]<40 or framepx[q['frame']]<10])
    assert len(visible)==len(specs) and minimum>=40 and min_frame>=10

main()


