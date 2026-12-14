from survey import *
s,p=parse(D/'input.na')
orig,o=parse(D/'../petro_armor_extract/input.na')
f=[tuple(set(map(int,ng.F[2*k:2*k+2].flat))) for k in range(6)]
for co in ('FF0000','00FF00','0000FF'):
 print('COLOR',co)
 sel=[(i,v) for i,v in p.items() if col(v)==co]
 rows=defaultdict(list)
 for i,a in sel:
    v,_=ng.mesh(a)
    rows[round(float(v[:,1].min()),4),round(float(v[:,1].max()),4),round(float(vec(a)[1]),4)].append((i,float(v[:,2].min()),float(v[:,2].max())))
 for (y0,y1,cy),z in sorted(rows.items()):
    print(y0,y1,cy,len(z),round(min(t[1] for t in z),5),round(max(t[2] for t in z),5))
 if co!='0000FF':
    for i,a in sel[:8]+sel[-5:]:
        v,_=ng.mesh(a);print(i,a.find('armor').get('value'),vec(a,'rotation').round(4),v.round(5).tolist())
print('BLUE PREDECESSORS')
for i,a in sorted(o.items()):
 if col(a)=='00FF00':
    v,_=ng.mesh(a)
    if v[:,2].max()>48 and v[:,1].max()>2.0:
        print(i,'kept',i in p,vec(a).round(6),v.round(5).tolist())
