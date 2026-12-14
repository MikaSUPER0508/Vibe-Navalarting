from pathlib import Path
import sys,json,hashlib,collections
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE/'_deps'))
if not (BASE/'_deps/numpy').exists():
    sys.path.insert(0,str(BASE.parent/'native_toolkit_20261116/_deps'))
import numpy as np

def load():
    v=[];vt=[];faces=[];uv=[];objects=[];mats=[];obj='';mat=''
    for line in (BASE/'source/射水鱼.obj').read_text('utf-8-sig').splitlines():
        s=line.split()
        if not s:continue
        if s[0]=='v':v.append(list(map(float,s[1:4])))
        elif s[0]=='vt':vt.append(list(map(float,s[1:3])))
        elif s[0]=='o':obj=' '.join(s[1:])
        elif s[0]=='usemtl':mat=s[1]
        elif s[0]=='f':
            ids=[int(t.split('/')[0])-1 for t in s[1:]]
            uids=[int(t.split('/')[1])-1 if '/' in t and t.split('/')[1] else -1 for t in s[1:]]
            for k in range(1,len(ids)-1):
                faces.append([ids[0],ids[k],ids[k+1]])
                uv.append([uids[0],uids[k],uids[k+1]])
                objects.append(obj);mats.append(mat)
    return np.array(v)*15,np.array(vt),np.array(faces),np.array(uv),np.array(objects),np.array(mats)

def main():
    v,vt,f,uv,objects,mats=load()
    rows=[]
    for name in dict.fromkeys(objects):
        ff=f[objects==name];vv=v[np.unique(ff)]
        rows.append(dict(name=str(name),faces=len(ff),vertices=len(vv),bounds=[vv.min(0).tolist(),vv.max(0).tolist()],materials=list(map(str,np.unique(mats[objects==name])))))
    report=dict(source=str(BASE/'source/射水鱼.obj'),sha256=hashlib.sha256((BASE/'source/射水鱼.obj').read_bytes()).hexdigest(),scale=15,vertices=len(v),faces=len(f),bounds=[v.min(0).tolist(),v.max(0).tolist()],objects=rows)
    (BASE/'source_inventory.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    np.savez_compressed(BASE/'source_mesh.npz',v=v,vt=vt,f=f,uv=uv,objects=objects,mats=mats)
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
