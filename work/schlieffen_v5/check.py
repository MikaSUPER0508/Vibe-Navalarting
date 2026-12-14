from collections import Counter
import json
import xml.etree.ElementTree as ET

import numpy as np

from study import INPUT,HERE,V4,tagged
from build import FINAL
from survey import ng,sha
from validate import load,read_geometry_audit,triangles,deviation,clearance
from rebuild import HULL,WATER,RIM,FLOOR,DECK,ANCHOR,J_AFT,J_BOW,HAWSE_START,HAWSE_END
from sections import cut


def node_dist(points,ref):
    distance=[]
    for p in ref:
        distance.append(float(np.linalg.norm(points-p,axis=1).min()))
    return dict(points=len(distance),max_mm=1000*max(distance))


def rim_join(parts,groups,mesh,build,stations):
    module={i for g,i in build['added']['Hawse'] if g==RIM}
    other=[i for i in groups[RIM] if i not in module]
    values={}
    for z in (J_BOW,HAWSE_START,HAWSE_END):
        near=lambda x: x[np.isclose(x[:,2],z,atol=.00009,rtol=0)]
        if z==J_BOW:
            before=[i for i in other if mesh[i][0][:,2].max()<=z+.00008]
            after=[i for i in other if mesh[i][0][:,2].min()>=z-.00008]
        else:
            before=list(module);after=other
        a=near(np.concatenate([mesh[i][0] for i in before]));b=near(np.concatenate([mesh[i][0] for i in after]))
        values[str(z)]={'module_to_neighbor':node_dist(b,np.unique(a,axis=0)),
                        'neighbor_to_module':node_dist(a,np.unique(b,axis=0))}
    return values


def unchanged(old,new,expected):
    stayed=old.keys()&new.keys()
    different=[i for i in stayed if ET.tostring(old[i])!=ET.tostring(new[i])]
    return dict(retained=len(stayed),changed_existing=different,deleted=sorted(old.keys()-new.keys(),key=int),
                expected=sorted(expected,key=int),resurrected=[])


def bow_profile(source,before,after):
    def extremity(mesh,y):
        xyz=cut(mesh,1,y).reshape(-1,3)
        return float(xyz[:,2].max()) if len(xyz) else np.nan
    heights=np.linspace(-9.516,-1.041,95)
    source_z=np.array([extremity(source,q) for q in heights])
    out={}
    for key,t in (('V4',before),('V5',after)):
        z=np.array([extremity(t,q) for q in heights]); err=np.abs(z-source_z)*1000
        i=int(np.nanargmax(err))
        out[key]=dict(samples=int(np.isfinite(err).sum()),P95_mm=float(np.nanpercentile(err,95)),max_mm=float(err[i]),
                      max_at=[float(heights[i]),float(source_z[i])])
    return out


def run():
    old,og,om=load(INPUT); prior,pg,pm=load(V4/'施里芬_船体阶段1_V4.na'); final,fg,fm=load(FINAL)
    plan=json.loads((HERE/'Build.json').read_text(encoding='utf-8'))
    added={i for vv in plan['added'].values() for _,i in vv}
    remove={i for vv in plan['removed'].values() for i in vv}
    target={i for i,p in old.items() if tagged(p)}
    result=read_geometry_audit(final,fg,fm,added)
    changes=unchanged(old,final,remove)
    changes['resurrected']=sorted((prior.keys()-old.keys())&final.keys(),key=int)
    result.update(current_sha256=sha(INPUT),final_sha256=sha(FINAL),red_count=len(target),
                  reds_remaining=list(target&final.keys()),changes=changes,chains=[i for i,e in final.items() if e.get('id')=='228'])
    t0=triangles(pg,pm); t1=triangles(fg,fm)
    z=np.load(HERE/'Stations.npz')
    result['rim_links']=rim_join(final,fg,fm,plan,z['bow'])
    result['bow']=deviation(z['source_bow'],t0,t1,np.linspace(121.50001,143.673,420),[-8,-6,-4,-2,-1.04,0,1.04,2,3.5,4.8,5.4,7.8],100)
    result['stern']=deviation(z['source_stern'],t0,t1,np.linspace(-138.435,-120.0001,420),[0,1.04,1.54,2.4,3.0,4.8,5.4],100)
    result['hawse_clearance']={k:clearance(t1,v) for k,v in plan['audit'].items() if k.startswith('hawse_')}
    result['forefoot_side_profile']=bow_profile(z['source_bow'],t0,t1)
    tip=z['stern'][-1,:,0];tip=tip[tip[:,2].argsort()]
    tubes=[fm[i][0] for i in plan['audit']['hawse_stern']['ids'] if final[i].find('color').get('hex')=='4F5150']
    local=np.concatenate(tubes)
    result['stern_liner_highest_relative_to_deck_mm']=float((local[:,1]-np.interp(local[:,2],tip[:,2],tip[:,1])-.11).max()*1000)
    result['removed_count']=len(remove);result['added_count']=len(added)
    result['native_deck_parts']=len(fg[DECK]);result['game_load']=False
    nearby=[]
    for i,v in fm.items():
        if v is not None and i in added:
            x,f=v
            if x[:,2].max()>121 and x[:,1].max()<-1.03998 and HULL in [g for arr in plan['added'].values() for g,k in arr if k==i]:
                nearby.append(i)
    result['bow_below_waterline_minus_1_04_new_parts']=len(nearby)
    actual_v4=json.loads((V4/'Build.json').read_text(encoding='utf-8'))
    result['v4_bow_below_waterline_minus_1_04_new_parts']=sum(1 for g,i in actual_v4['added']['Bow']
        if g==HULL and pm[i][0][:,1].max()<-1.03998)
    assert len(final)<=2500 and not (result['reds_remaining'] or result['chains'] or result['front_failed'] or result['nonpositive'])
    assert not (result['serious_fold'] or changes['changed_existing'] or changes['resurrected'])
    assert result['stern_liner_highest_relative_to_deck_mm']<0
    (HERE/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print({k:result[k] for k in ('parts','type_counts','reds_remaining','chains','front_failed','nonpositive','duplicate_meshes',
                                 'serious_fold','rim_links','hawse_clearance')})
    print('bow P95',[(y,round(q['before']['P95_mm'],1),round(q['after']['P95_mm'],1)) for y,q in result['bow'].items() if len(q)==2])
    print('stern P95',[(y,round(q['before']['P95_mm'],1),round(q['after']['P95_mm'],1)) for y,q in result['stern'].items() if len(q)==2])
    print('changes',len(changes['changed_existing']),changes['resurrected'],len(changes['deleted']),len(changes['expected']))
    return result


if __name__=='__main__':
    run()
