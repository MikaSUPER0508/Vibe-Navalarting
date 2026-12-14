from base import *
from collections import Counter

BOW=np.array([[55.47,4.21718352,4.98189889,5.19039889],
              [58.4985,3.5055,5.214,5.4225],[60.9525,2.868,5.3925,5.601],
              [63.18,2.214,5.547,5.7555],[65.001,1.59,5.664,5.8725],
              [66.2205,1.116,5.7375,5.946],[67.215,.6705,5.7975,6.0075],
              [68.3025,.123,5.868,6.078]])
# Wide endpoint and its radiused turn into the stern counter, sampled on the
# original shell/roof intersection. The counter's cutouts remain separate.
AST=np.array([-66.3075,-66.0015,-65.277,-64.3755,-63.168,-61.1895,-59.6655,-58.4985,-57.28])

def aft_sections():
    rows=[]
    for z in AST:
        seg,_=B.cut(T,z)
        v=seg.reshape(-1,3)
        f=v[v[:,1]>3.25]
        x=max(f[:,0])
        y=max(f[abs(f[:,0]-x)<.00005,1])
        vals=f[abs(f[:,0]-x)<.00005,1]
        bottom=y-.087
        if y-min(vals)>.025:bottom=min(max(min(vals),y-.109),y-.040)
        rows.append([z,x,bottom,y])
    return np.array(rows)

def near_strip(v,rows,extension=.004):
    z0,z1=rows[[0,-1],0]
    if v[:,2].min()<z0-extension or v[:,2].max()>z1+extension:
        return False
    if np.min(abs(v[:,0]))<.07 or np.prod([v[:,0].min(),v[:,0].max()])<=0:return False
    z=v[:,2]
    x,low,high=[np.interp(z,rows[:,0],rows[:,k]) for k in (1,2,3)]
    d=abs(v[:,0])-x
    return max(d)<.018 and min(d)>-.054 and np.min(v[:,1]-low)>-.071 and np.max(v[:,1]-high)<.024

def geom_dedupe(s):
    old={}
    removed=[]
    targets=['Bow Hull','Deck','Anchor Recesses','Stern Hull','Deck Edges']
    for group in targets:
        for i in list(s.groups[group]):
            if i<5000 or i>=7000 or s.parts[i].get('id')!='701':continue
            v,_=R.actual(s.parts[i])
            if v[:,2].min()<54.8 and v[:,2].max()>-55.:
                continue
            key=tuple(sorted(map(tuple,np.round(v,5))))
            if key in old:
                s.remove(i,'Remove overlapping duplicate at the end deck')
                removed.append(i)
            else:old[key]=i
    return removed

def split_fullwidth_caps(s):
    result={}
    for i,name in [(5028,'Bow Hull'),(5454,'Stern Hull')]:
        if i not in s.parts:continue
        p=s.parts[i]
        v,f=R.actual(p)
        sides=[]
        for sign in (-1,1):
            eligible=[q for q in f.reshape(6,2,3) if min(v[q,0].ravel()*sign)>0.]
            assert len(eligible)==1,(i,sign,len(eligible))
            q=v[np.unique(eligible[0])]
            frames=[]
            for z in (q[:,2].max(),q[:,2].min()):
                section=q[abs(q[:,2]-z)<.0001]
                hi=section[np.argmax(section[:,1])]
                lo=section[np.argmin(section[:,1])]
                d=[sign*.043,0,0]
                frames.extend([hi,hi-d,lo,lo-d])
            sides.append(np.array(frames))
        s.remove(i,'Replace full-width overlapping edge ledge with outboard plates')
        result[i]=[s.solid(q,name,'Outboard plate at the old deck-edge transition',R.HULL) for q in sides]
    return result

def area_local(v):
    return np.linalg.norm(np.cross(v,np.roll(v,-1,axis=0)).sum(0))

def rails(s):
    report={}
    report['removed_transverse_ledges']=split_fullwidth_caps(s)
    for name,rows,groups,g,thickness in [
        ('bow',BOW,('Deck','Bow Hull','Anchor Recesses'),'Bow Hull',.0195),
        ('stern',aft_sections(),('Deck','Stern Hull','Deck Edges'),'Stern Hull',.024)]:
        z_range=rows[[0,-1],0]
        ids=[]
        for dep in groups:
            for i in s.groups[dep]:
                if i>=7000 or s.parts[i].get('id')!='701':continue
                v,f=R.actual(s.parts[i])
                if near_strip(v,rows,extension=.027 if name=='bow' else .008):
                    ids.append(i)
        # End connectors include the upper compound piece and its reflection.
        if name=='bow':
            ids.extend(i for i in (5393,5392) if
                i in s.parts and near_strip(R.actual(s.parts[i])[0],rows,.025))
        ids=sorted(set(ids))
        for i in ids:s.remove(i,'Replace layered '+name+' edge with single co-edged fascia')
        new=[]
        for a,b in zip(rows,rows[1:]):
            for sign in (-1,1):
                def cross(row):
                    z,x,low,high=row
                    inner=x-thickness
                    return np.array([[x,high,z],[inner,high,z],[x,low,z],[inner,low,z]])*[sign,1,1]
                new.append(s.solid(np.r_[cross(b),cross(a)],g,
                    'One closed solid strip on each edge section',R.HULL))
        report[name]={'source_strip_removed':ids,'single_layer_fascia':new,'sections':rows.tolist()}
        print(name,'rails removed',len(ids),ids,'new',len(new),flush=True)
    report['duplicated_solids_removed']=geom_dedupe(s)
    return report


