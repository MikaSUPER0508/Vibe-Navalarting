from survey_rebuild import INPUT, resolved, np
from rebuild import HULL, WATER, FLOOR, DECK, RIM


def join_inventory(p,g,m,z,s):
    for group in (HULL,WATER,FLOOR,DECK,RIM):
        near=[];straddle=[];end=[]
        for i in g.get(group,[]):
            if not m[i]:
                continue
            v,f=m[i];w=(v[:,2]-z)*s
            if w.min()<-.001 and w.max()>.001:
                straddle.append((i,np.round(v[:,2],4).tolist(),np.round(v[:,1].min(),4),np.round(v[:,1].max(),4)))
            if w.min()<-.001 and w.max()>=-.0002 and w.max()<=.001:
                near.append((i,np.round(v[abs(w)<.0002,:2],5).tolist()))
            if w.max()>.001 and w.min()>=-.001:
                end.append(i)
        print(group,'removed',len(end),'straddlers',straddle,'lines',near)


if __name__=='__main__':
    p,g,m=resolved(INPUT)
    for z,s in ((121.5,1),(-120.,-1)):
        print(z);join_inventory(p,g,m,z,s)
