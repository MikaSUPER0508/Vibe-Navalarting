from layout import *
from shapely.ops import nearest_points
from scipy.spatial import cKDTree
from shapely.geometry import Point
def oldwall(y):
 ids={i for i in by if tags.get(str(i))==f'bulwark_{y}'}
 for rec in M['upper_rails']:
    if rec['y']==y:ids.update(i for i in rec['solid_wall_end_parts'] if i in by)
 ids.update(i for i in (590,655,658,659) if i in by and abs(bounds(by[i])[0,1]-y)<.16)
 return sorted(i for i in ids if vec(by[i],'position')[2]>0)
def ringpath(g):
 return union_all([p.exterior for p in portions(g,.1)])
def centerpaths(y,domain):
    ids=oldwall(y);boundary=ringpath(domain)
    if not ids or boundary.is_empty:return []
    out=[]
    for i in ids:
        p=by[i];ab=axis(p)
        if np.linalg.norm(ab[0]-ab[1])<.016:continue
        # Retain V15's marked gate ends and existing access breaks. Put the
        # wall inner edge on the nearest supported platform contour.
        pos=[]
        for pt in ab:
            point=Point(pt);foot=np.array(nearest_points(point,boundary)[1].coords[0])
            limit=1.20 if y==22.0755 else .70
            if np.linalg.norm(foot-pt)>limit:foot=pt
            pos.append(foot)
        if np.linalg.norm(pos[1]-pos[0])<.024 or (np.array(pos[1])-pos[0])@(ab[1]-ab[0])<=.002*np.linalg.norm(ab[1]-ab[0]):
            pos=list(ab)
        out.append((i,ab,np.array(pos)))
    # Reuse one node for each miter already shared by neighboring original panels.
    xx=np.array([p for _,a,_ in out for p in a])
    if not len(xx):return []
    tree=cKDTree(xx);visited=set();points=np.array([p for _,_,a in out for p in a])
    for n,p in enumerate(xx):
        if n in visited:continue
        group=tree.query_ball_point(p,.012);visited.update(group)
        if len(group)>1:points[group]=np.mean(points[group],0)
    return [(i,ab,points[2*k:2*k+2]) for k,(i,ab,p) in enumerate(out)]
def walls(edit,y,g):
    refs=centerpaths(y,g);records=[];walk=[];geometry=[]
    for i,ab,pts in refs:
        a,b=pts
        if np.linalg.norm(b-a)<.015:continue
        v=b-a;v/=np.linalg.norm(v);n=np.array([-v[1],v[0]])
        mid=(a+b)/2
        if g.buffer(.0001).intersection(Point(mid+.08*n).buffer(.04)).area>g.buffer(.0001).intersection(Point(mid-.08*n).buffer(.04)).area:n=-n
        red=color(by[i])=='FF0000'
        geometry.append((i,a,b,v,n,red))
    def joint(p,n,thickness):
        ns=[m for i,a,b,v,m,red in geometry if not red and min(np.linalg.norm(p-a),np.linalg.norm(p-b))<.003 and m@n>-.35]
        if len(ns)==2 and abs(np.linalg.det(ns))>.05:
            delta=np.linalg.solve(np.asarray(ns),[thickness]*2)
            if np.linalg.norm(delta)<.24:return p+delta
        return p+n*thickness
    # Adjacent marked panels share the inset node even when the chords turn.
    ends=[(i,k,p-.052*n) for i,a,b,d,n,red in geometry if red for k,p in enumerate((a,b))]
    rail_nodes={(i,k):p for i,k,p in ends}
    if ends:
        tree=cKDTree([p for i,k,p in ends])
        for u,v in sorted(tree.query_pairs(.043)):
            i,k,p=ends[u];j,l,q=ends[v]
            if i!=j:rail_nodes[i,k]=rail_nodes[j,l]=(p+q)/2
    meshes=np.load(D/'rails.npz')
    for i,a,b,d,n,red in geometry:
        old=by[i];oldtop=bounds(old)[1,1]
        if red:
            # Put the center of each post foot inside the walking surface.
            a=rail_nodes[i,0];b=rail_nodes[i,1]
            length=np.linalg.norm(b-a);nom={1277:1,1278:2,1279:3,1280:5}
            kind=min(nom,key=lambda k:abs(np.log(length/nom[k])))
            e=copy.deepcopy(next(q for q in by.values() if q.get('id')=='1277'));e.set('id',str(kind))
            e.attrib.pop('mirroredPartId',None)
            d=(b-a)/length
            for tag,values in [('position',[(a[0]+b[0])*.5,y+.01,(a[1]+b[1])*.5]),('scale',[1,1/np.ptp(meshes['v'+str(kind)][:,1]),length/nom[kind]]),('rotation',[0,math.degrees(math.atan2(d[0],d[1]))%360,0])]:
                for k,value in zip('xyz',values):e.find(tag).set(k,fmt(value))
            e.find('color').set('hex','6F7275');edit.replace(i,e,'marked_low_rail')
            records.append(dict(id=i,action='low_rail',tier=y,rail_type=kind,a=a,b=b))
        else:
            outer=[joint(a,n,.10),joint(b,n,.10)]
            ring=np.array([a,b,outer[1],outer[0]])
            if not Polygon(ring).is_valid or Polygon(ring).area<.001:ring=np.array([a,b,b+n*.1,a+n*.1])
            keep=Polygon(ring).difference(mask(y).buffer(.002,join_style=2))
            out=[]
            for poly in portions(keep,.001):
                q=np.asarray(poly.simplify(.0001).exterior.coords)[:-1]
                if len(q)==4 and poly.convex_hull.area-poly.area<.00001:out.append(q)
                else:out.extend(cells(poly))
            if not out:
                edit.remove([i],'clear_stair_entry');continue
            for k,part in enumerate(out):
                e=prism(part,y-.10,oldtop,old)
                if k==0:edit.replace(i,e,'front_bulwark');ident=i
                else:ident=edit.append(e,'front_bulwark',edit.memberships([i]))
                walk.append(Polygon(part));records.append(dict(id=ident,source=i,action='wall',tier=y,a=a,b=b))
    return records,closed(walk)

