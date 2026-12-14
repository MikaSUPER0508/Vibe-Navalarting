import json

from build_rebuild import HERE, FINAL, INPUT, HULL,WATER, ng, np, resolved
from check_v7 import nearest, stacks
from validate import series


def main():
    pp,gg,mm=resolved(INPUT)
    for i in gg[HULL]:
        vv=mm[i][0]
        if vv[:,1].min()<2.95<vv[:,1].max() and 99.<vv[:,2].max()<124.:
            print('bow sloped course',i,vv[:,2].min(),vv[:,2].max())
    p,g,m=resolved(FINAL,True);b=json.loads((HERE/'Build.json').read_bytes())
    for s,k in ((1,'Bow'),(-1,'Stern')):
        record=b['borders'][str(s)];z=record['z'];raw=stacks(m,record['retained'])
        global_hull=[m[i][0][m[i][1]] for i in set(g[HULL])|set(g[WATER]) if i in p]
        exterior=np.concatenate(global_hull)
        print(k,'seam profiles',record['rows'][-13:])
        for y in np.linspace(2.72,4.29,18):
            req=np.interp(y,np.asarray(record['rows'])[:,0],np.asarray(record['rows'])[:,2])
            a=series(raw,y,[z-s*.01],1)[0];b2=series(exterior,y,[z-s*.01],1)[0]
            if not np.isfinite(a) or abs(req-a)>.003:
                print(np.round([y,req,a,b2],5).tolist())
    for part in ('6151','6142','6176','6557','6558'):
        if part in p:
            groups=[a for a,ids in g.items() if part in ids]
            print(part,p[part].get('id'),p[part].find('color').get('hex'),groups,m[part][0].mean(0).round(3).tolist())
    plan=json.loads((HERE/'Build.json').read_bytes())
    for name,x in plan['apertures'].items():
        print(name,'lead',x['lead_ids'],'outside fair',x['fair']['parts'],'bevel',x['skin']['parts'])


if __name__=='__main__':
    main()
