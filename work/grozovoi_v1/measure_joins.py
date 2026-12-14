from build_v1 import *

def plant(parts, axis, level, is_left):
    out=[]
    for p in parts:
        v,f=N.mesh(p)
        if np.min(v[:,axis])>level+.001 or np.max(v[:,axis])<level-.001:
            continue
        if is_left and v[:,axis].min()>level-.0002:continue
        if not is_left and v[:,axis].max()<level+.0002:continue
        tri=v[f]
        val=tri[:,:,axis]
        for ab in [(0,1),(1,2),(2,0)]:
            exact=np.max(abs(val[:,list(ab)]-level),axis=1)<.000018
            out.extend(tri[exact][:,list(ab)])
        if np.any((val.min(1)<level-1e-8)&(val.max(1)>level+1e-8)):
            q,_=cut(tri,level,axis)
            out.extend(q)
    out=np.array(out)
    return out[np.linalg.norm(out[:,0]-out[:,1],axis=1)>1e-8]

def closest(q,s):
    a=s[:,0]
    d=s[:,1]-a
    num=np.einsum('qsi,si->qs',q[:,None]-a,d)
    den=np.einsum('si,si->s',d,d)
    t=np.clip(num/den,0,1)
    return np.min(np.linalg.norm(q[:,None]-a-t[:,:,None]*d,axis=2),axis=1)

def samples(row,max_step=.08):
    return np.concatenate([np.linspace(a,b,int(np.linalg.norm(a-b)/max_step)+2) for a,b in zip(row,row[1:])])

def main():
    m=ET.parse(MODEL).find('ship')
    parts={int(p.get('instanceId')):p for p in m.findall('part')}
    groups={g.get('name'):[parts[int(i)] for i in g.get('ids').split(',')] for g in m.findall('./partGroups/group')}
    old=[p for i,p in parts.items() if i<=1548]
    new=[p for i,p in parts.items() if i>1548]
    build=json.loads((D/'build.json').read_text())
    st=build['stations']
    cases=[]
    cases.append(('Stern to retained midbody',2,AFT,np.asarray(st['stern'][0]),new,old))
    cases.append(('Bow to retained midbody',2,BOW,SAVED['side20'],old,new))
    cases.append(('Stern to transom',2,CAP,np.asarray(st['stern'][-1]),new,new))
    bow=np.asarray(st['bow'])
    rows=bow[:,-1,:]
    rows=rows[rows[:,2]>=BOW_RAW-.00003]
    cases.append(('Bow side below anchor recess',1,BOW_BAND,rows,new,new))
    result={}
    for name,axis,z,row,p1,p2 in cases:
        positive=samples(row)
        q=np.r_[positive,positive*[-1,1,1]]
        left,right=plant(p1,axis,z,True),plant(p2,axis,z,False)
        a,b=closest(q,left),closest(q,right)
        s=np.maximum(a,b)
        result[name]={'samples':len(q),'maximum_mm':float(s.max()*1000),'within_1_mm':int((s<=.001).sum()),'worst_point':q[s.argmax()].tolist()}
        print(name,result[name], 'components mm',a.max()*1000,b.max()*1000)
    return result

if __name__ == '__main__':
    main()

