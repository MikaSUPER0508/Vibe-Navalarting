from pathlib import Path
import json
import sys

from snapshot import D,parse,save

sys.path[:0]=[str(D.parent/'petro_v11_refine_20261121'/'_read_assets'),
              r'D:\GPT\2026-10-28\navalart-na-3000-vanguard-napoli-prussia\work\pylibs']
import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler


GAME=Path(r'D:\STEAM\steamapps\common\NavalArt\NavalArt_Data')
SUPPLEMENT={
    GAME/'mods/Weapon Collection/weapon collection.namod':{'35419','35616','35731'},
    GAME.parents[2]/'workshop/content/842780/2782055546/soviet radar set.namod':{'1940015'},
    GAME.parents[2]/'workshop/content/842780/2818775621/soviet director set.namod':{'1950213'},
}


def vector(x):
    return np.array([x.x,x.y,x.z],float)


def matrix(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])


def visible_geometry(go, orientation=np.eye(3), offset=np.zeros(3), root=True):
    components=[(ptr.type.name,ptr.read()) for ptr in (s.component for s in go.m_Component)
                if ptr and ptr.type.name in ('Transform','MeshFilter','SkinnedMeshRenderer')]
    trans=next(v for k,v in components if k=='Transform')
    if not root:
        offset=offset+orientation@vector(trans.m_LocalPosition)
        orientation=orientation@matrix(trans.m_LocalRotation)@np.diag(vector(trans.m_LocalScale))
    for k,c in components:
        if k=='Transform' or not c.m_Mesh:
            continue
        mesh=c.m_Mesh.read();h=MeshHandler(mesh);h.process()
        if not len(h.m_Vertices):
            continue
        v=np.asarray(h.m_Vertices)@orientation.T+offset
        f=np.array([entry for sub in h.get_triangles() for entry in sub],int)
        if len(f)==0:
            continue
        if np.linalg.det(orientation)<0:
            f=f[:,[0,2,1]]
        yield v,f
    for prev in trans.m_Children:
        obj=prev.read().m_GameObject.read()
        if not obj.m_IsActive:
            continue
        yield from visible_geometry(obj,orientation,offset,False)


def find_records(env,requested):
    objects=list(env.objects)
    found={}
    for ob in objects:
        if ob.type.name!='ResourceManager':
            continue
        for name,ptr in ob.read().m_Container:
            key=name.rsplit('/',1)[-1]
            if key in requested and name.lower().startswith('parts/'):
                try:
                    found[key]=ptr.read()
                except Exception:
                    continue
    for ob in objects:
        if ob.type.name!='GameObject':
            continue
        n=ob.peek_name()
        if n in requested and n not in found:
            found[n]=ob.read()
    return found


def read_meshes(found,archive,coverage,errors):
    for key,go in found.items():
        try:
            chunks=list(visible_geometry(go))
            if not chunks:
                errors[key]='no static mesh in registered prefab'
                continue
            verts=[];faces=[];n=0
            for v,f in chunks:
                verts.append(v);faces.append(f+n);n+=len(v)
            archive['v'+key]=np.concatenate(verts);archive['f'+key]=np.concatenate(faces)
            coverage[key]=[len(archive['v'+key]),len(archive['f'+key])]
        except Exception as exc:
            errors[key]=str(exc)


def main():
    _,parts=parse(D/'input.na')
    requested={e.get('id') for e in parts.values()}-{'701','0','1669','251'}
    env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
    archive={};coverage={};errors={}
    read_meshes(find_records(env,requested),archive,coverage,errors)
    del env
    mod_status={}
    for path,ids in SUPPLEMENT.items():
        needed=ids & (requested-set(coverage))
        if not needed:
            continue
        if not path.exists():
            mod_status[path.name]='package unavailable'
            continue
        try:
            mod=UnityPy.load(str(path))
            found=find_records(mod,needed)
            read_meshes(found,archive,coverage,errors)
            mod_status[path.name]=sorted(needed & set(coverage))
            del found,mod
        except Exception as exc:
            mod_status[path.name]=str(exc)
    temporary=D/'local_prefabs_temp.npz'
    np.savez_compressed(temporary,**archive)
    temporary.replace(D/'local_prefabs.npz')
    report=dict(asset=str(GAME/'resources.assets'),mod_prefabs=mod_status,parts=coverage,errors=errors,
                unavailable=sorted(requested-set(coverage),key=int))
    save('prefab_coverage.json',report)
    print('Mesh types',len(coverage),'of',len(requested),'unavailable',report['unavailable'],errors)


if __name__=='__main__':
    main()
