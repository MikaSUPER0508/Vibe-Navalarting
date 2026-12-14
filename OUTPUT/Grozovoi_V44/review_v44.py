from build_v44 import *
from build_v39 import height,obj
from shapely.geometry import MultiPoint

CANDIDATE_GROUPS=(
 ('小甲板舱盖','rm060',[46,48,49,50,150],2,'按 OBJ 外径，用两件 0 号做围座和盖板。'),
 ('大甲板舱盖','rm286',[26,82,191,192,336,337],3,'按盖板轮廓做围座、盖板和把手。'),
 ('蘑菇通风帽','rm221',[16,17,63,64,65,288,294,295,296,297,298,299,300],3,'沿用 V27 的三件式圆座、细颈和帽沿。'),
 ('立式通风筒','rm295',[27,29,31,32,33,194,195,196,197],3,'比照源件的圆截面，按底座、筒身、罩帽控制件数。'),
 ('双柱系缆桩','rm281',[73,74,75,76,185,186,187,188],1,'采用现有原版 172 号样件，按 OBJ 纵向放置。'),
 ('导缆器','rm282',[77,81],1,'复用艏部原版 175 号样件，按源件舷侧朝向落位。'),
 ('卷缆盘','rm290',[83,86,87,88],3,'用现有艏部卷盘的原生滚筒和支座做法，按艉部 OBJ 尺寸调整。'),
 ('卷缆盘','rm291',[193,338,339,340,341],3,'同上，保留这一型号的原始直径与轴向。'),
 ('消防栓','cm011',[1,2,35,36,111,112,114,115,206,209],4,'先选艏艉及主甲板已有支承的 10 处。'),
)

def find_support(tris,lo,hi,skin):
    # Use the actual OBJ foot vertices, then probe their perimeter and centre
    # against the nearest saved horizontal bearing surface.
    v=np.unique(tris.reshape(-1,3).round(6),axis=0)
    foot=v[v[:,1]<lo[1]+max(.012,.13*(hi[1]-lo[1]))]
    hull=MultiPoint(foot[:,[0,2]]).convex_hull
    if hull.area<1e-6:
        return None
    frame=np.array(hull.exterior.coords)[:-1]
    c=np.array(hull.centroid.coords[0])
    sample=np.r_[frame,(frame+np.roll(frame,-1,axis=0))/2,c[None,:]]
    terr=skin[(skin[:,:,1].max(1)>=lo[1]-.16)&(skin[:,:,1].min(1)<=lo[1]+.17)]
    # Filter to the local floor layer before taking the top hit.
    terr=terr[np.all((terr[:,:,[0,2]].min(1)<=sample.max(0)+.025)&
                     (terr[:,:,[0,2]].max(1)>=sample.min(0)-.025),axis=1)]
    if not len(terr):
        return None
    y=height(terr,sample)
    if not np.isfinite(y).all() or min(y)<lo[1]-.15 or max(y)>lo[1]+.16 or np.ptp(y)>.10:
        return None
    return [len(y),round(float(min(y)-lo[1]),4),round(float(max(y)-lo[1]),4)]

def audit():
    digest_report=json.loads((D/'Verification.json').read_text('utf8'))
    assert digest(MODEL)==digest_report['sha256']
    _,ship,p=read(MODEL)
    groups=group_ids(ship)
    deck_ids=groups['Deck']+groups['Deck Edges']+groups['Upper Screens']
    tris=B.triangles(p,deck_ids)
    n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    skin=tris[(n[:,1]>.80*np.linalg.norm(n,axis=1))&(tris[:,:,1].max(1)>2.5)]
    source=obj()
    audit_rows=json.loads((D/'Detail_Survey.json').read_text('utf8'))
    rows={r['obj']:r for r in audit_rows}
    results=[]
    for group,prefix,indices,cost,method in CANDIDATE_GROUPS:
        found=[]; pending=[]
        for i in indices:
            key=next(k for k in source if k.startswith(prefix+'_') and k.endswith('_'+str(i)))
            t=source[key]; lo,hi=t.min((0,1)),t.max((0,1))
            bearing=find_support(t,lo,hi,skin)
            row=rows[key]
            assert not any(x[0]<.45 for x in row['existing_candidates']),key
            if bearing is None:
                pending.append(key)
            else:
                found.append((key,bearing,row['center']))
        results.append((group,cost,method,found,pending))
    count=len(p)
    estimate=sum(cost*len(items) for _,cost,_,items,_ in results)
    assert count+estimate<=4500
    chapters=['# 雷暴 V44 · OBJ 细节核对',
              '',
              f'V44 实际为 {count:,} 件，离 4,500 件上限还有 {4500-count} 件。原始 OBJ 在存档坐标中等比放大 15 倍。以实际甲板表面复测下列源件的底座轮廓，并在当前存档中排查同位件。',
              '',
              '| 细节 | 底座轮廓有承托的位置 | 预计件数 | 做法 |',
              '| --- | ---: | ---: | --- |']
    for group,cost,method,found,pending in results:
        chapters.append(f'| {group} | {len(found)} | {cost*len(found)} | {method} |')
    chapters+=['',f'表中位置合计 {sum(len(items) for _,_,_,items,_ in results)} 处，预计 {estimate} 件。全部纳入时预计 {count+estimate:,} 件，预算余量 {4500-count-estimate} 件。预计件数以表内做法计算。',
               '','同 OBJ 对位确认已有的例子包括艏部两只小舱盖、艏部两只卷盘和艉绞盘。救生筏、挂壁救生圈、消防箱和信号灯仍需核对支架或挂点。',
               '','## 位置清单','']
    for group,cost,method,found,pending in results:
        if found:
            chapters.append(f'- {group}。OBJ 对象编号为 '+ '、'.join(key.rsplit('_',1)[-1] for key,*_ in found)+'。')
        if pending:
            chapters.append(f'  - 需调整承托的位置为 '+ '、'.join(key.rsplit('_',1)[-1] for key in pending)+'。')
    (D/'OBJ_细节核对.md').write_text('\n'.join(chapters)+'\n',encoding='utf8')
    write_json(D/'Detail_Budget.json',{'sha256':digest(MODEL),'v44_part_count':count,'part_limit':4500,
              'estimated_additions':estimate,'result':[{'category':g,'future_parts_per_site':c,'candidates':ok,
               'needs_support_review':bad} for g,c,_,ok,bad in results]})
    print(count,estimate,count+estimate,[(g,len(items)) for g,_,_,items,_ in results])

if __name__=='__main__':audit()
