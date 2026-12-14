from assemble_v22 import *
b=LIVE.read_bytes();(D/'reassigned_snapshot.na').write_bytes(b)
_,_,o,og=read_parts(D/'user_v21_uploaded.na')
_,_,n,g=read_parts(D/'reassigned_snapshot.na')
print('sha',sha256(b).hexdigest(),'count',len(n),'gone',set(o)-set(n),'new',set(n)-set(o))
col=lambda p:part_color(p)
for i,p in n.items():
    c=col(p)
    r,g0,b=map(lambda j:int(c[j:j+2],16),(0,2,4))
    color_mark=(g0>205 and r<65 and b<75) or (b>180 and r<80) or (r>220 and g0<65 and b<65 and vec(p)[1]>10) or c=='D9AE2E'
    if color_mark and p.get('id') in ('701','0'):
        v,f=ng.mesh(p)
        print(i,c,vec(p).round(4).tolist(),v.min(0).round(5).tolist(),v.max(0).round(5).tolist())
print('mark changes',[(i,col(o[i]),col(n[i])) for i in o.keys()&n.keys() if col(o[i])!=col(n[i])])

