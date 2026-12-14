from tune import *
_,ship,parts=load(SOURCE)
spec=read_spec()['parts'];remove_auxiliary(ship,parts)
shell=structural_shell(ship,parts)
keys,pos,mass,vol=hyd.rows(parts,spec,[]); pos=pos.astype(float); mass=mass.astype(float);vol=vol.astype(float)
ok=np.array([parts[i].get('id')=='701' and parts[i].find('vertexData').get('sym')=='None' and np.all(hyd.xml_xyz(parts[i].find('scale'))==1) for i in keys])
mask=np.array([i in shell and y<.36 and k for i,y,k in zip(keys,pos[:,1],ok)])
elig=keys[mask];loc=pos[mask]
xyz,d,orig,cap=capacity(parts,elig)
hull=np.isin(keys,list(shell))
upper=~hull & np.isin(keys,[i for i,q in parts.items() if q.get('id') in ('0','701','5') and q.get('ignorePhysics') is None])
ori=np.array([int(parts[i].find('armor').get('value')) for i in keys])
vmo=vol@pos
for TARGET in range(20005,21000,15):
    need=TARGET-report(parts,spec)['volume_at_target_m3']; f=TARGET/(vol.sum()+need)
    for k in range(10,14):
        q=np.clip((ori[mask]+k)*.008,.1,100.)
        c=np.vstack((np.ones(len(elig)),q,((q[:,None]-f)*loc).T))
        bounds=list(zip(np.zeros(len(elig)),cap))+[(None,None)]*3
        for j in range(4,15):
            rho=np.clip((ori+k*hull+j*upper)*.008,.1,100.)
            m=np.where(hull|upper,rho*vol,mass)
            b=np.r_[need,TARGET-m.sum(),f*vmo+TARGET*np.array([0,-.001,0])-m@pos]
            ce=np.c_[c,np.r_[np.zeros((2,3)),np.eye(3)]]
            obj=np.r_[np.zeros(len(elig)+3),np.ones(3)]
            mat=np.c_[np.zeros((6,len(elig))),np.r_[np.eye(3),-np.eye(3)],np.r_[-np.eye(3),-np.eye(3)]]
            r=linprog(obj,A_eq=np.c_[ce,np.zeros((5,3))],b_eq=b,A_ub=mat,b_ub=np.zeros(6),bounds=bounds+[(0,None)]*3)
            if r.success and np.linalg.norm(r.x[-6:-3])<5: print(TARGET,k,j,np.round(r.x[-6:-3]/TARGET,5),flush=True)