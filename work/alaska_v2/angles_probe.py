from check import *

_,before=get_parts(INPUT)
meta=json.loads((D/"Build.json").read_text("utf8"))
_,after=get_parts(MODEL)
a=world_by_id(before)
b=world_by_id(after)
flag=set(meta["markers"]["00FF00"])
items=[]
for i in range(63):
    for r in range(14):
        j=id_for(i,r)
        for k,ja,ka in ((id_for(i+1,r),1,0),(id_for(i,r+1),0,1)):
            if k not in b or j not in b or (j not in flag and k not in flag):
                continue
            def angle(parts):
                n=unit(normals(np.array([parts[j][F[6+ja]],parts[k][F[6+ka]]])))
                return np.degrees(np.arccos(np.clip(n[0]@n[1],-1,1)))
            items.append((angle(b),angle(a),i,r,j,k,b[j].mean(0).round(2).tolist()))
print(*sorted(items,reverse=True)[:30],sep="\n")
