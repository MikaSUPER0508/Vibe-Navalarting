from supervisor_check import *

def inspect_file(path):
    doc=E.parse(path).find('ship'); entries=parts(path); stats=Counter(); issues=defaultdict(list); minima={}; geometry={}
    stats['parts']=len(doc.findall('part')); stats['unique']=len(entries)
    groups=doc.findall('partGroups/group'); stats['groups']=len(groups)
    for group in groups:
        ids=[int(k) for k in group.get('ids').split(',') if k]
        if set(ids)-set(entries) or len(set(ids))!=len(ids) or int(group.get('primary')) not in ids:issues['group'].append(group.get('name'))
    for i,p in entries.items():
        if p.get('id')!='701':continue
        stats['701']+=1; v,f=mesh(p);geometry[i]=v
        changed=i not in orig or orig[i].get('id')!='701' or set(map(tuple,v.round(6)))!=set(map(tuple,mesh(orig[i])[0].round(6)))
        ss={'volume':volume(v,f),'front_first_z':np.cross(v[1]-v[0],v[2]-v[0])[2],'front_second_z':np.cross(v[1]-v[2],v[3]-v[2])[2],'mean_front_z_difference':v[:4,2].mean()-v[4:,2].mean()}
        for label,x in ss.items():
            if x<=0:issues[label].append(i)
            if label not in minima or x<minima[label][0]:minima[label]=[float(x),i]
        if changed:stats['geometrically_changed_701']+=1
        if len(set(map(tuple,v.round(6))))!=8:issues['changed_repeated_vertices' if changed else 'inherited_repeated_vertices'].append(i)
        if i not in orig and (p.find('color').get('deckType')=='Wooden' or p.find('color').get('hex')=='39464D'):
            stats['new_wood_and_window_finishes']+=1
            if p.get('ignorePhysics')!='true':issues['finish_physics'].append(i)
    # Coincident endpoints from adjoining pieces must match in all 3 world dimensions.
    def closest(v,a):return np.min(np.linalg.norm(v-a,axis=1))
    def contact(i,j):
        a,b=geometry[i],geometry[j];d=sorted(min(np.linalg.norm(q-k) for k in b) for q in a);return d
    forward=[max(contact(ids,ids+1)[:4]) for ids in list(range(31000,31005))+list(range(31006,31011))]
    forward.append(max(contact(11949,30000)[:4])); wallfloor=[max(contact(31000+i,30014+i%6)[:2]) for i in range(12)]
    aftwalls=[max(contact(i,j)[:4]) for i,j in zip(am['bulwark'],am['flared_cap'])]
    aftdeck=[max(contact(i,j)[:4]) for i,j in zip(am['wood_walkway'],am['platform_substrate'])]
    fp=lambda i:MultiPoint(geometry[i][:,[0,2]]).convex_hull
    aftwood=unary_union([fp(i) for i in am['wood_walkway']]);aftfeet=unary_union([fp(i) for i in am['bulwark']]); lower=unary_union([fp(i) for i in am['platform_substrate']])
    ref=data['gsb038_schlieffen_1944_midback_59__26'];ts=ref[(abs(ref[:,:,1]-12.7785)<.000001).all(1)];ts=ts[(ts[:,:,2].max(1)<-20.)&(ts[:,:,2].min(1)>-35)&(np.abs(ts[:,:,0]).max(1)<7)];ref=polys(ts)
    seam={'fore_continuous_walls':float(max(forward)),'fore_floor_edge':float(max(wallfloor)),'aft_wall_cap':float(max(aftwalls)),'aft_wood_floor':float(max(aftdeck))}
    aft={'wall_wood_intersect_m2':aftwood.intersection(aftfeet).area,'wall_substrate_intersect_m2':lower.intersection(aftfeet).area,'uncovered_obj_m2':ref.difference(aftwood.union(aftfeet)).area,'wood_outside_obj_m2':aftwood.difference(ref).area}
    # Identify round brackets in the open space under the forward side galleries.
    braces=[]
    for i,p in entries.items():
        if p.get('id')!='0' or i in orig:continue
        t=tr(p);q=t.reshape(-1,3);low,high=q.min(0),q.max(0)
        if 6.7<abs(q[:,0].mean())<7.5 and 32.4<low[2] and high[2]<39.4 and high[1]<15.4:braces.append((i,q[:,0].mean(),high-low))
    struts={side:len([i for i,x,dim in braces if x*sign>0]) for side,sign in [('port',-1),('starboard',1)]}
    return {'sha256':sha(path),'counts':stats,'minima':minima,'issues':dict(issues),'seams_m':seam,'aft_deck':aft,'under_gallery_braces':struts}

if __name__=='__main__':
    path=Path(sys.argv[1]);print(json.dumps(inspect_file(path),ensure_ascii=False,indent=2))
