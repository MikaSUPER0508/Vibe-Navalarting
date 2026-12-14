from common import *
from find_openings import planar_obj
from study import T, MAT,OB

def main():
    root,by=load(SOURCE)
    reg=json.loads((D/'opening_survey.json').read_text('utf8'))
    original_build=PRIOR_BUILD['superstructure_bodies']
    types=dict((i,q['tag']) for q in original_build for i in q['new'])
    for rr in reg:
        y=rr['y']
        for q in rr['untreated_holes']:
            p=Polygon(q['shape'])
            print('\nOPENING', y,np.round(p.bounds,4),round(p.area,4))
            m=(T[:,:,1].min(1)<y+.2)&(T[:,:,1].max(1)>y-.23)
            t=T[m];o=OB[m];mt=MAT[m]
            sel=np.all((t[:,:,[0,2]].max(1)>=np.array(p.bounds[:2])-.065)&
                       (t[:,:,[0,2]].min(1)<=np.array(p.bounds[2:])+.065),axis=1)
            nearby=t[sel]
            # Distinguish original ladder/hatch details from unreachable
            # negative spaces inside the roofs.
            from collections import Counter
            print('OBJ matching objects:',Counter((str(a)[:47],str(b)[:4]) for a,b in zip(o[sel],mt[sel])).most_common(12))
            print('V12 native blockers:')
            x0,z0,x1,z1=p.bounds
            for i,e in by.items():
                if e.get('id') not in ['0','701']:continue
                v,f=ng.mesh(e);lo=v.min(0);hi=v.max(0)
                if not (hi[1]>y-2.55 and lo[1]<y+.77 and hi[0]>x0 and lo[0]<x1 and hi[2]>z0 and lo[2]<z1):
                    continue
                s=footprint(e)
                if s.intersection(p).area>.008:
                    print(i,e.get('id'),types.get(i),np.round([lo[1],hi[1]],4),round(s.intersection(p).area,4),e.find('color').attrib)

if __name__=='__main__':
    main()
