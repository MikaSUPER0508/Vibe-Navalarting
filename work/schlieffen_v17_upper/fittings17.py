import numpy as np
from model17 import FLOOR,RIM,WOOD,HULL,ng,GRAY,METAL,FIXTURE,unit
from inspect_inputs import cut
from fairlead_tip import construct_tip
import fairlead_tip


class Deck:
    def __init__(self,e):
        a=[]
        r=[]
        for i in e.mesh_members((FLOOR,RIM,WOOD)):
            t=e.tris(i)
            if t is not None:
                a.append(t)
                if i in e.groups.get(RIM,[]) or (i in e.new and e.new[i][0]==RIM):
                    r.append(t)
        self.t=np.concatenate(a)
        self.r=np.concatenate(r)
        self.low=self.t[:,:,[0,2]].min(1)
        self.high=self.t[:,:,[0,2]].max(1)

    def height(self, xz):
        values=[]
        for x,z in np.atleast_2d(xz):
            mask=((self.low<=[x+1.e-7,z+1.e-7])&(self.high>=[x-1.e-7,z-1.e-7])).all(1)
            top=ng.ray_hits(np.array([x,52.,z]),np.array([0.,-1.,0.]),self.t[mask])
            values.append(52.-float(top.min()) if len(top) else np.nan)
        return np.array(values)

    def edge(self,station,side=1):
        q=cut(self.r,2,float(station)).reshape(-1,3)
        if not len(q):
            return None
        x=(q[:,0]*side).max()
        # Follow the top of the real rim. Its width can change above the
        # lip as the deck turns inboard both at the ends and at transitions.
        candidates=q[q[:,0]*side>=x-.065]
        h=float(candidates[:,1].max())
        return np.array([side*x,h,station])


def attach_tip(e,deck):
    # Complete the missing narrow center deck sitting between V16's
    # paired right/left rim pieces 6219 and 6220.
    old=e.meshes[6219][0]
    stations=np.unique(old[:,2].round(5))
    assert len(stations)==2
    band=[]
    for z in stations:
        limb=old[abs(old[:,2]-z)<.0001]
        inner=limb[:,0].min()
        y=limb[:,1].min()
        hi=limb[:,1].max()
        band.append(np.array([[-inner,y,z],[inner,y,z],[inner,hi,z],[-inner,hi,z]]))
    i=e.slab(FLOOR,band[0],band[1],METAL,role="艏尖导缆底座缺口齐平补板",armor=5)
    deck=Deck(e)
    links=[]
    contacts=[]
    stations=(141.545,141.66455,142.253845,142.74894,143.144085,143.43352)
    for side in (1.,-1.):
        eaves=[]
        for z in stations:
            reach=deck.edge(z,side)
            if reach is None:
                reach=np.mean([deck.edge(z-.00015,side),deck.edge(z+.00015,side)],axis=0)
            x,y=reach[:2]
            inner=x-side*np.interp(z,[141.545,143.144085],[.46,.56])
            eaves.append(np.array([[inner,y-.038,z],[x-side*.009,y-.037,z],
                                    [x,y,z],[inner,y+.087,z]]))
            contacts.append([x,y,z])
        for a,b in zip(eaves,eaves[1:]):
            links.append(e.slab(FIXTURE,a,b,GRAY,role="导缆底脚沿勾边共曲线座",armor=6))
    e.plan["tip_rim"]=dict(infill=i, mounts=links, contacts=contacts)
    return Deck(e)


def bow_fittings(e,deck):
    deck=attach_tip(e,deck)
    def y(z):
        v=float(deck.height([0.,z])[0])
        return v if np.isfinite(v) else float(deck.edge(z)[1])
    def x(z):
        return float(deck.edge(z)[0])
    fairlead_tip.deck=y
    fairlead_tip.mwidth=x
    fairlead_tip.SHELL=GRAY
    construct_tip(e)
    e.plan["fairlead"]["rim_foot_ids"]=e.plan["tip_rim"]["mounts"]
    c=np.array([[0.,91.662,9.183],[4.830,91.662,9.156],[5.205,91.621,9.142],
       [5.607,91.546,9.129],[5.995,91.422,9.115],[6.401,91.227,9.101],
       [6.745,90.997,9.089],[7.053,90.730,9.079],[7.289,90.424,9.070],
       [7.436,90.069,9.065],[7.486,89.688,9.064]])
    row=np.r_[c[:0:-1]*[-1.,1.,1.],c]
    xy=row[:,:2]
    normal=[]
    for k in range(len(xy)):
        a=xy[max(k-1,0)]
        b=xy[min(k+1,len(xy)-1)]
        n=unit(np.array([-(b-a)[1],(b-a)[0]]))
        normal.append(n)
    normal=np.array(normal)
    lo=xy-normal*.058
    hi=xy+normal*.058
    base=deck.height(xy)-.025
    ids=[]
    for j in range(len(xy)-1):
        k=j+1
        lower=np.array([[lo[j,0],base[j],lo[j,1]],[lo[k,0],base[k],lo[k,1]],
                        [hi[k,0],base[k],hi[k,1]],[hi[j,0],base[j],hi[j,1]]])
        upper=lower.copy()
        upper[:,1]=row[[j,k,k,j],2]-.105
        ids.append(e.slab(FIXTURE,lower,upper,GRAY,role="OBJ半包围前挡浪板",armor=8))
        if j<len(xy)//2 and j in (0,3,7,9):
            for side in (1.,-1.):
                a=np.array([xy[j+1,0],(upper[0,1]+base[j])*.5,xy[j+1,1]])
                a[0]*=side
                z=a[2]-.68
                b=[a[0],float(deck.height([a[0],z])[0])-.035,z]
                ids.append(e.beam(FIXTURE,b,a,.17,.13,"挡浪板背撑",GRAY,8))
    e.plan["fittings"].append(dict(type="wavebreak",members=ids,path=np.c_[xy[:,0],base,xy[:,1]].tolist(),
                                  roof=row[:,2].tolist()))
    return deck

