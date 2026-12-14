from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
s=np.load(D/'source.npz'); v=s['v'];f=s['f'];c=np.load(D/'components.npz');ix=c['indices'][c['labels']==c['order'][0]];T=v[f[ix]];P=np.unique(T.reshape(-1,3),axis=0)
fig,axes=plt.subplots(2,3,figsize=(16,10))
report={}
for row,(name,z0) in enumerate([('front',0),('rear',-22.5)]):
    p=P[(abs(P[:,0])<2.6)&(abs(P[:,2]-z0)<4.1)&(P[:,1]>8.5)]
    report[name]=[]
    ys,ct=np.unique(np.round(p[:,1],4),return_counts=True)
    print(name,'rings',list(zip(ys[ct>=12],ct[ct>=12])))
    for y in ys[ct>=12]:
        q=p[abs(p[:,1]-y)<.00008]; print('y',y,'n',len(q),'lo',np.round(q.min(0),4),'hi',np.round(q.max(0),4))
        report[name].append(dict(y=float(y),points=q.tolist()))
    for y in [8.6,10.0,14,17.5,18.5,19.5,20.5]:
        seg=[]
        for tri in T:
            hits=[]
            for a,b in [(tri[0],tri[1]),(tri[1],tri[2]),(tri[2],tri[0])]:
                if (a[1]-y)*(b[1]-y)<0:hits.append(a+(b-a)*(y-a[1])/(b[1]-a[1]))
            if len(hits)==2:
                q=np.array(hits)
                if np.all(abs(q[:,0])<2.7) and np.all(abs(q[:,2]-z0)<4.2):seg.append(q)
        for q in seg:axes[row,0].plot(q[:,0],q[:,2]-z0,label=f'{y}' if False else None,lw=.7)
    axes[row,0].set_title(name+' horizontal sections');axes[row,0].set_aspect('equal');axes[row,0].grid()
    axes[row,1].scatter(p[:,2]-z0,p[:,1],s=2);axes[row,1].set_title(name+' side vertices');axes[row,1].set_aspect('equal');axes[row,1].grid()
    axes[row,2].scatter(p[:,0],p[:,1],s=2);axes[row,2].set_title(name+' front vertices');axes[row,2].set_aspect('equal');axes[row,2].grid()
fig.tight_layout();fig.savefig(D/'sections.png',dpi=140)
(D/'sections.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
