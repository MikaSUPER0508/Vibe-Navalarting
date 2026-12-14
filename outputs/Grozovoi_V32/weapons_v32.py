from survey_v32 import *
from build_v31 import GROUP
STOCK=np.load(D/'Native_Meshes.npz')
WEAPONS={
    '129': [3,45,216],
    '35205': [106,107],
    '35419': [108,109,110,215],
}
codes={i:k for k,objs in WEAPONS.items() for i in objs}
MOUNT_KEYS={'129':('bow34','stern41','midfront98'), '35205':('midback65','midback66')}
FOUNDATIONS={i:k for code,objs in MOUNT_KEYS.items() for i,k in zip(WEAPONS[code],objs)}
SOURCE_KEYS={int(k.rsplit('_',1)[1]):k for k in input_tree.files if k.startswith(('rgm','rgt','rga'))}

def contact(t,base_group=False):
    pts=np.unique(t.reshape(-1,3).round(5),axis=0)
    vals=np.unique(pts[:,1])
    base=pts[np.abs(pts[:,1]-vals[int(base_group)])<.00003]
    return (base.min(0)+base.max(0))*.5

def local_rotation(yaw):
    return N.rotation(ET.Element('rotation',x='0',y=str(yaw),z='0'))

def weapon_plan():
    result={}
    for k,fields in WEAPONS.items():
        vs, fs=STOCK['v'+k],STOCK['f'+k]
        v=np.unique(vs.round(5),axis=0)
        ring=v[v[:,1]<v[:,1].min()+.00004]
        native=(ring.min(0)+ring.max(0))*.5
        for i in fields:
            source=SOURCE_KEYS[i]
            target=mesh_obj(source)
            q=contact(target,k=='35205')
            src=np.unique(target.reshape(-1,3).round(5),axis=0)
            # Fix the axis on the mounting circle and compare both surfaces for
            # the four cardinal storage orientations.
            probe_source=src[np.linspace(0,len(src)-1,150,dtype=int)]
            vm=v[np.linspace(0,len(v)-1,150,dtype=int)]-native
            scores=[]
            core=(np.max(vs[fs,1],axis=1)>native[1]+.25)
            for yaw in (0,90,180,270):
                R0=local_rotation(yaw)
                probe=vm@R0.T+q
                ad=A.H.distance(probe,target)
                bd=A.H.distance((probe_source-q)@R0+native,vs[fs[core]])
                scores.append(float(np.mean(np.minimum(ad,2.))+np.mean(np.minimum(bd,2.))))
            options=(0,90,180,270)
            j=int(np.argmin(scores))
            result[i]={'code':k,'source':source,'mount':q.tolist(),'yaw':options[j],
                       'local_bottom_center':native.tolist(),'scores':scores}
            if i in FOUNDATIONS:result[i]['foundation']=FOUNDATIONS[i]
            print(i,k,q.round(4),options[j],np.round(scores,4),flush=True)
    return result

if __name__=='__main__':
    (D/'Weapon_Plan.json').write_text(json.dumps(weapon_plan(),indent=2),encoding='utf-8')

