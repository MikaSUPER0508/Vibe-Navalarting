from supervisor_check import *

def contact_results(path):
    ps=parts(path); result={}
    for side in ['fore','aft']:
        tubes=[i for i,r in fm.items() if r==side+' hollow vent']; shelves=[i for i,r in fm.items() if r==side+' vent shelf']; t=np.concatenate([tr(ps[i]) for i in shelves]); ledge=polys(t[abs(t[:,:,1]-23.038).max(1)<1.e-5]);rows={}
        for i in tubes:
            m=tr(ps[i]);lo=m[:,:,1].min();b=polys(m[np.max(abs(m[:,:,1]-lo),axis=1)<1.e-5]);rows[i]=b.intersection(ledge).area/b.area
        result[side]={'count':len(rows),'unseated':{i:x for i,x in rows.items() if x<1.e-8},'min_bottom_contact':min(rows.values()),'mean_bottom_contact':np.mean(list(rows.values()))}
    result['fore_deck_bottom']=fore_deck_contact(ps)
    return result

def fore_deck_contact(ps):
    steel=[]; wood=[]
    for i,p in ps.items():
        pos=p.find('position');
        if p.get('id') not in ['0','701'] or abs(float(pos.get('z'))-34)>35 or abs(float(pos.get('y'))-10)>10:continue
        t=tr(p); flat=t[(t[:,:,1].max(1)<10.41)&(t[:,:,1].min(1)>10.37)&(np.ptp(t[:,:,1],axis=1)<.0000001)]
        if not len(flat):continue
        upward=np.cross(flat[:,1]-flat[:,0],flat[:,2]-flat[:,0])[:,1]>0
        if i not in orig and p.find('color').get('deckType')=='Wooden':
            for a in flat[~upward]:wood.append([i,float(a[0,1]),Polygon(a[:,[0,2]])]);
        elif p.find('color').get('deckType')!='Wooden':
            for y_ in np.unique(flat[:,0,1].round(6)):
                ts=flat[upward & (np.abs(flat[:,0,1]-y_)<.000001)];
                if len(ts):steel.append([i,float(y_),polys(ts)])
    tree=STRtree([pp for i,h,pp in steel]);over=[]
    for i,h,p in wood:
        for j in tree.query(p,predicate='intersects'):
            k,h2,q=steel[j]; inter=p.intersection(q)
            if h2-h>.001 and inter.area>1.e-8:over.append((i,k,h2-h,inter));
    return {'penetrating_area_m2':unary_union([p for i,j,h,p in over]).area,'max_m':max((h for i,j,h,p in over),default=0),'wood_ids':sorted(set(i for i,j,h,p in over))}

if __name__=='__main__': print(json.dumps(contact_results(Path(sys.argv[1])),indent=2))
