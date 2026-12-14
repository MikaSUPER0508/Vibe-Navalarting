from assemble_v22 import *
from collections import defaultdict
import importlib.util
from fit_sample import OUT as SMALL_OUT, INSIDE as SMALL_IN, Y as SMALL_Y

INPUT=D/'latest_marked_v21.na'
OUT=ROOT/'outputs/Petropavlovsk_V23_Reassigned_Deflectors.na'
EXPECTED='60b343a860fcbf7c60846ebdb9e8e852870ebd8e6d57907116473512a106f00e'
BLUE=((15579,63),(15594,15593))
WIDTH=.05025

class Builder:
    def __init__(self,old,groups):
        self.old=old
        self.groups=groups
        self.replace={}
        self.added={}
        self.roles={}
        self.groupadd=defaultdict(list)
        self.next=max(old)+1
        self.shared=[]
        self.rail_seats=[]
        self.bays=[]
        self.small_ribs=[]
        self.big_ribs=[]
        self.faces_by_role=defaultdict(list)
        self.reports={}

    def members(self,i):
        return sorted({k for k,v in self.groups.items() if i in v}|{'4','9'})

    def add(self,element,role,owner):
        n=self.next
        self.added[n]=element
        self.roles[n]=role
        self.faces_by_role[role].append(n)
        for k in self.members(owner):self.groupadd[k].append(n)
        self.next+=1
        return n

    def solid(self,v,role,owner,color=COLOR,threshold=.003):
        v=signed_order(np.asarray(v,float))
        e=ng.convex_error(v,ng.F)
        assert e<threshold,(role,owner,e,v.round(6))
        return self.add(ng.make_vertex_hull(self.next,v,color=color,armor=8,physics=False,decimals=8),role,owner)

    def cylinder(self,a,b,r,role,owner):
        e=ng.make_round_hull(self.next,np.asarray(a),r,np.asarray(b),r,color=RAIL_COLOR,gloss=0,armor=8,physics=False,decimals=8)
        return self.add(e,role,owner)

    def restyle(self,i,v,role,color=COLOR):
        v=signed_order(np.asarray(v))
        p=deepcopy(self.old[i])
        q=ng.make_vertex_hull(i,v,color=color,physics=False,decimals=8)
        for k in ('vertexData','position','rotation','scale'):
            a=p.find(k);a.attrib.clear();a.attrib.update(q.find(k).attrib)
        p.find('color').set('hex',color)
        self.replace[i]=p
        self.roles[i]=role
        self.faces_by_role[role].append(i)
        return i

    def recolor(self,i,hexcode):
        p=deepcopy(self.old[i]);p.find('color').set('hex',hexcode);self.replace[i]=p

    def yellow(self,v21):
        for i in YELLOW:
            live_v,_=ng.mesh(self.old[i])
            v,_=ng.mesh(v21[i])
            assert np.max(abs(v-live_v))<.000025
            v[[0,1,4,5]]=.5*(v[[0,1,4,5]]+v[[2,3,6,7]])
            self.restyle(i,v,'yellow_base')
            sv,_=ng.mesh(v21[i+1])
            sv[:4]=v[[4,5,6,7]]
            self.restyle(i+1,sv,'yellow_upper_join')
            self.shared.append((i,i+1))
        self.shared.extend(zip(YELLOW,YELLOW[1:]))
        self.shared.extend(zip([i+1 for i in YELLOW],[i+1 for i in YELLOW[1:]]))

    def red_rail(self):
        ext,ins,ns=route(self.old,RED,[0,7.])
        path=(ext+ins)/2
        # The rail bases remain in the original footprint, aligned to the
        # aft deck edge, with a short retained floor flange under each run.
        base=22.0855
        height=1.10
        for j,i in enumerate(RED):
            edge=slice(j,j+2)
            foot=self.solid(brick(ins[edge],ext[edge],ins[edge],ext[edge],21.9755,base),'red_rail_footing',i)
            a,b=path[edge]
            nt=max(1,ceil(np.linalg.norm(b-a)/.81))
            for m,u in enumerate(np.linspace(0,1,nt+1)):
                if j>0 and not m:continue
                pt=a+u*(b-a)
                nod=self.cylinder(np.insert(pt,1,base-.013),np.insert(pt,1,base+height),.023,'red_rail_post',i)
                self.rail_seats.append((nod,foot))
            for h,r in [(height,.018),(.70*height,.013),(.40*height,.013)]:
                aa=np.insert(a,1,base+h-r)
                bb=np.insert(b,1,base+h-r)
                t=unit(bb-aa)
                self.cylinder(aa-.010*t,bb+.010*t,r,'red_rail_bar',i)

    def large(self,ids,center,deck,top,projection,base_setback,lip_flare):
        original,inside,n=route(self.old,ids,center)
        end_axes=(unit(inside[0]-original[0]),unit(inside[-1]-original[-1]))
        path=offset_path(original,n,-projection,end_axes)
        # A single shared XZ boundary for each height. All offset distances are
        # measured perpendicular to the relevant marked exterior span.
        cavity=projection+base_setback
        offsets=lambda distance:offset_path(original,n,distance,end_axes)
        folds_out=(path,offsets(.051-projection),offsets(.051-projection),path)
        folds_in=(offsets(.021-projection),offsets(.072-projection),offsets(.072-projection),offsets(.021-projection))
        back_outer=offsets(base_setback)
        back_inner=offsets(base_setback+WIDTH)
        upper_outer=offsets(base_setback-lip_flare)
        upper_inner=offsets(base_setback-lip_flare+WIDTH)
        # The upper inward face ends above the groove, as on the OBJ.
        y=(top-.300,top-.201,top-.1005,top)
        flare_y=top-.181
        row_ys=np.asarray(sorted({deck,*y[:3],flare_y,top-.021}))
        assert deck<y[0]<y[1]<flare_y<y[2]
        run=[]
        for j,i in enumerate(ids):
            a=slice(j,j+2)
            source_y=ng.mesh(self.old[i])[0][:,1].min()
            back=self.restyle(i,brick(back_inner[a],back_outer[a],back_inner[a],back_outer[a],source_y,flare_y),'green_large_back')
            lip_id=self.solid(brick(back_inner[a],back_outer[a],upper_inner[a],upper_outer[a],flare_y,top-.003),
                              'green_large_lip',i)
            foot=self.solid(brick(back_outer[a],path[a],back_outer[a],path[a],source_y,deck),'green_large_shelf',i,'687C88')
            f=[]
            for k in range(3):
                f.append(self.solid(brick(folds_in[k][a],folds_out[k][a],folds_in[k+1][a],folds_out[k+1][a],y[k],y[k+1]),'green_large_fold',i))
            run.append((back,lip_id,foot,*f))
            self.shared.extend([(back,lip_id),*zip(f,f[1:])])
            for u in np.linspace(.06,.94,17):
                q=(1-u)*path[j]+u*path[j+1]+n[j]*(.072+cavity-lip_flare)/2
                self.bays.append(('large',np.insert(q,1,top+.027),deck))
            seg=path[j+1]-path[j]
            L=np.linalg.norm(seg);t=unit(seg)
            count=max(1,ceil(L/.74))
            us=[(u+.5)/count for u in range(count)]
            if j==0:us.insert(0,.018/L)
            if j==len(ids)-1:us.append(1-.018/L)
            for u in us:
                center=path[j]+u*seg
                # Move each rib tip with the outer fold and its root with the
                # rear wall. Keep every 701 solid in the same transverse plane.
                edge_dist=np.interp(row_ys,[deck,*y[:3],top],[.021,.021,.072,.072,.021])-.005
                roots=cavity-.006-np.clip((row_ys-flare_y)/(top-.003-flare_y),0,1)*lip_flare
                zz=lambda d:np.array([center+n[j]*d-t*.0105,center+n[j]*d+t*.0105])
                parts=[]
                for k in range(len(row_ys)-1):
                    parts.append(self.solid(brick(zz(roots[k]),zz(edge_dist[k]),zz(roots[k+1]),zz(edge_dist[k+1]),
                                                  row_ys[k],row_ys[k+1]),'green_large_rib',i))
                self.shared.extend(zip(parts,parts[1:]))
                self.big_ribs.append((parts,f,np.insert(center+n[j]*.069,1,(y[1]+y[2])/2)))
        for a,b in zip(run,run[1:]):self.shared.extend(zip(a,b))

    def small(self):
        # Side + inward ninety-degree return at original ×15 OBJ coordinates.
        outer=np.array([[3.993,9.5505],[3.993,15.0525],[2.751,15.0525]])
        shoulder=np.array([[4.0935,9.5505],[4.0935,15.153],[2.751,15.153]])
        norms=np.array([[-1.,0.],[0.,-1.]])
        u=offset_path(outer,norms,WIDTH)
        su=offset_path(shoulder,norms,WIDTH)
        lo=12.9755; mid=14.103; top=14.283
        for sign,ids,neighbor in [(1,BLUE[0],15578),(-1,BLUE[1],15595)]:
            flip=np.array([sign,1])
            run=[]
            for j,i in enumerate(ids):
                a=slice(j,j+2)
                back=self.restyle(i,brick(u[a]*flip,outer[a]*flip,u[a]*flip,outer[a]*flip,lo,mid),'blue_small_back')
                lip=self.solid(brick(u[a]*flip,outer[a]*flip,su[a]*flip,shoulder[a]*flip,mid,top),'blue_small_lip',i)
                self.shared.append((back,lip))
                pieces=[]
                for k in range(3):
                    p=self.solid(brick(SMALL_IN[k][a]*flip,SMALL_OUT[k][a]*flip,SMALL_IN[k+1][a]*flip,SMALL_OUT[k+1][a]*flip,
                                       SMALL_Y[k],SMALL_Y[k+1]),'blue_small_fold',i)
                    pieces.append(p)
                self.shared.extend(zip(pieces,pieces[1:]))
                run.append((back,lip,*pieces))
                for s in np.linspace(.06,.94,15):
                    q=(1-s)*SMALL_OUT[0][j]+s*SMALL_OUT[0][j+1]+norms[j]*.105
                    self.bays.append(('small',np.insert(q*flip,1,top+.025),None))
            self.shared.extend(zip(*run))
            # Aft boundary meets the adjoining old wrap at the original
            # stock height. A short blending segment is buried below the lip.
            if neighbor in self.old:
                v,_=ng.mesh(self.old[neighbor])
                corners=np.unique(v[np.abs(v[:,1]-v[:,1].min())<2e-5][:,[0,2]],axis=0)
                fore_points=corners[np.argsort(corners[:,1])[-2:]]
                fore_points=fore_points[np.argsort(abs(fore_points[:,0]))]
                in_path=np.array([fore_points[0],u[0]*flip])
                out_path=np.array([fore_points[1],outer[0]*flip])
                if np.linalg.norm(in_path[0]-in_path[1])>.008:
                    self.solid(brick(in_path,out_path,in_path,out_path,lo,14.1255),'blue_lower_join',ids[0])
            src_fold,turn,orig_ribs,ends=bank(1)
            for rib in orig_ribs:
                self.small_rib(rib,flip,ids)
            # Original end stiffener: flush with the aft closure and the
            # inner return at the two ends of this assembly.
            for j in range(2):
                owner=ids[j]
                self.small_end(j,flip,owner)
        assert len(self.small_ribs)==18

    def small_rib(self,mesh,flip,ids):
        verts=np.unique(mesh.reshape(-1,3),axis=0)
        lower=verts[np.isclose(verts[:,1],13.683)][:,[0,2]]
        upper=verts[np.isclose(verts[:,1],14.2635)][:,[0,2]]
        dock=lower.mean(0)
        distances=np.linalg.norm(upper-dock,axis=1)
        tip=upper[np.argsort(distances)[-2:]].mean(0)
        n=unit(tip-dock)
        tangent=np.array([-n[1],n[0]])
        width=np.ptp(lower@tangent)/2
        assert .008<width<.014
        y=(13.683,13.983,14.0835,14.103,14.1825,14.2635)
        tips=[]
        for yy in (13.683,13.983,14.0835,14.1825,14.2635):
            at=verts[np.isclose(verts[:,1],yy)][:,[0,2]]
            tips.append(float(np.max((at-dock)@n)))
        tips.insert(3,tips[2])
        role=ids[1] if abs(n[1])>abs(n[0]) else ids[0]
        p=lambda d:np.array([dock+n*d-tangent*width,dock+n*d+tangent*width])*flip
        ts=[]
        for k in range(len(y)-1):
            r0=-.003
            r1=-.003
            if y[k]>14.103:r0+=(y[k]-14.103)/.180*.10
            if y[k+1]>14.103:r1+=(y[k+1]-14.103)/.180*.10
            ts.append(self.solid(brick(p(r0),p(tips[k]),p(r1),p(tips[k+1]),y[k],y[k+1]),'blue_small_rib',role))
        self.shared.extend(zip(ts,ts[1:]))
        self.small_ribs.append(ts)

    def small_end(self,j,flip,owner):
        # A short closure at each true footprint end; this is part of the
        # folded structure, not an extension across the open platform.
        points=np.array([[3.993,9.5605],[2.9955,15.0525]])[j:j+1]
        n=np.array([[1.,0.],[0.,1.]])[j]
        t=np.array([-n[1],n[0]])
        q=points[0]
        y=(13.675,13.983,14.0835,14.103,14.1825,14.2635)
        out=(.010,.232,.1935,.1935,.1935,.232)
        p=lambda d:np.array([q+n*d-t*.0095,q+n*d+t*.0095])*flip
        seq=[]
        for k in range(len(y)-1):
            shoulder=lambda yy:max(0,yy-14.103)/.18*.1005-.004
            seq.append(self.solid(brick(p(shoulder(y[k])),p(out[k]),p(shoulder(y[k+1])),p(out[k+1]),y[k],y[k+1]),'blue_small_end',owner))
        self.shared.extend(zip(seq,seq[1:]))

def build():
    b=INPUT.read_bytes()
    assert sha256(b).hexdigest()==EXPECTED
    assert sha256((D/'reassigned_snapshot.na').read_bytes()).hexdigest()==EXPECTED
    _,ship,old,g=read_parts(INPUT)
    _,_,prev,_=read_parts(BASE)
    assert {i for i,p in old.items() if part_color(p)=='00FF00'}==set(GREEN_UP)|set(sum(GREEN_MID,[]))|GREEN_DECK
    assert {i for i,p in old.items() if part_color(p)=='0000FF'}==set(sum([list(x) for x in BLUE],[]))
    assert all(part_color(old[i])=='FF0000' for i in RED)
    k=Builder(old,g)
    k.yellow(prev)
    for i in GREEN_DECK:k.recolor(i,'687C88')
    k.red_rail()
    k.large(GREEN_UP,[0.,10.],22.0855,23.4375,.220,.051,.094)
    for ids in GREEN_MID:
        sign=np.sign(ng.mesh(old[ids[0]])[0][0,0])
        k.large(ids,[sign*1.79,9.6],17.5855,18.5375,.154,.058,.079)
    k.small()
    remove=set(RED)
    from v23_verify import verify
    payload=splice(b,k.replace,remove,k.added,k.groupadd,ship)
    temp=D/'v23_candidate.na'
    temp.write_bytes(payload)
    _,s2,new,g2=read_parts(temp)
    assert set(new)==set(old)-remove|set(k.added)
    assert dict(s2.attrib)==dict(ship.attrib)
    assert all(s(new[i])==s(old[i]) for i in old.keys()-k.replace.keys()-remove)
    assert all(g2[key]==old_ids-remove|set(k.groupadd.get(key,())) for key,old_ids in g.items())
    metrics=verify(k,new)
    metrics.update(sha256=sha256(payload).hexdigest(),source_sha=EXPECTED,parts=len(new),before=len(old),
                   removed=sorted(remove),modified=sorted(k.replace),roles=k.roles,classes=dict(Counter(k.roles.values())))
    OUT.write_bytes(payload)
    (D/'v23_verification.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
    print(json.dumps({a:b for a,b in metrics.items() if a!='roles'},indent=2))

if __name__=='__main__':build()

