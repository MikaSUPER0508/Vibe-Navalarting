from livery_v27 import *
from build_v26 import Q,PAINT
from collections import Counter, defaultdict
from upper import ring

ABOVE='17202B'
WATER=('685443','ADABA8','293442')
NAVY='0E2744'
SLATE='596C80'
STERN_BLUE=[(-68,.319,3.70),(-65.55,.319,3.58),(-63.7,.319,2.66),
           (-61.3,.319,1.98),(-58.5,.319,1.62),(-54.,.319,1.61),
           (-49.,.319,1.70),(-46.5,.319,1.52),(-44.6,.319,1.08),(-42.8,.319,.319)]

def band(rows):
    """Convex patches bounded by shared Z stations, in Y/Z coordinates."""
    return [np.array([[a,z0],[b,z0],[d,z1],[c,z1]]) for (z0,a,b),(z1,c,d) in zip(rows,rows[1:])]

def shapes():
    # Points follow the two native UV views from the source texture survey.

    swell=[(23.55,.319,.319),(25.,.319,.69),(27.,.319,.89),(29.6,.319,1.30),
           (33.5,.319,1.37),(35.4,.319,1.75),(38.,.319,2.72),(39.9,.319,3.00),
           (41.8,.319,2.69),(43.25,.319,2.37),(44.55,.319,1.69),(45.35,.319,.319)]
    ribbon=[(17.78,.319,.32),(19.0,.319,1.61),(20.4,.319,1.70),(22.1,.40,1.82),
            (23.42,.95,2.49),(25.0,1.84,3.46),(27.0,2.70,3.85),
            (28.33,3.25,3.85),(29.72,3.77,3.785)]
    wedge=[(40.24,2.73,2.74),(41.65,2.61,3.25),(43.0,2.24,4.08),
           (44.10,1.66,4.75),(44.65,.97,4.79),(45.30,.323,.324)]
    return [(SLATE,x) for x in band(ribbon)+band(wedge)]+[(NAVY,x) for x in band(STERN_BLUE)+band(swell)]

def half(poly,a,b,left):
    if not len(poly):return poly
    edge=b-a
    distances=(edge[0]*(poly[:,1]-a[1])-edge[1]*(poly[:,0]-a[0]))*left
    out=[]
    for i,p in enumerate(poly):
        j=i-1
        if (distances[i]>=-1e-10)!=(distances[j]>=-1e-10):
            t=distances[j]/(distances[j]-distances[i])
            out.append(poly[j]+t*(p-poly[j]))
        if distances[i]>=-1e-10:
            out.append(p)
    return np.asarray(out).reshape(-1,2)

def subtract(poly,mask):
    if R.area(R.intersect(poly,mask))<1e-7:return [poly]
    if np.sum(mask[:,0]*np.roll(mask[:,1],-1)-mask[:,1]*np.roll(mask[:,0],-1))<0:
        mask=mask[::-1]
    result=[]
    cut=poly
    for a,b in zip(mask,np.roll(mask,-1,axis=0)):
        keep=half(cut,a,b,-1)
        if R.area(keep)>1e-6:
            result.append(keep)
        cut=half(cut,a,b,1)
    return result

def clean(poly):
    poly=np.asarray(poly).reshape(-1,2)
    for i in range(2):
        poly=poly[np.linalg.norm(poly-np.roll(poly,1,axis=0),axis=1)>1.0e-6]
        if len(poly)<3:
            return poly
        a=poly-np.roll(poly,1,axis=0)
        b=np.roll(poly,-1,axis=0)-poly
        sharp=abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])>4e-8
        poly=poly[sharp]
    return poly

def paint_labels(patterns):
    yy=Y1-(np.arange(H)+.5)/SCALE
    zz=Z0+(np.arange(W)+.5)/SCALE
    labels=np.zeros((H,W),np.uint8)
    for shade,poly in patterns:
        test=np.ones_like(labels,dtype=bool)
        orient=np.sign(np.sum(poly[:,0]*np.roll(poly[:,1],-1)-poly[:,1]*np.roll(poly[:,0],-1)))
        for a,b in zip(poly,np.roll(poly,-1,axis=0)):
            edge=b-a
            test&=orient*(edge[0]*(zz[None,:]-a[1])-edge[1]*(yy[:,None]-a[0]))>=-1e-9
        labels[test&(labels==0)]=1 if shade==NAVY else 2
    return labels

def combine_plane(patches):
    # The real face plane is shared. Merge convex neighbours only when the
    # union has the same area and fits a single native four-corner outer face.
    stack=list(patches)
    packed=[]
    while stack:
        q,owners=stack.pop()
        k=0
        while k<len(stack):
            p,other=stack[k]
            if np.any(np.minimum(q.max(0),p.max(0))<np.maximum(q.min(0),p.min(0))-3e-6):
                k+=1
                continue
            try:
                hull=ring(np.r_[q,p],tol=4e-7,max_nodes=18)
            except ValueError:
                k+=1
                continue
            if len(hull)>4 or abs(R.area(hull)-R.area(q)-R.area(p))>1.1e-5:
                k+=1
                continue
            if R.area(R.intersect(q,p))>1e-6:
                k+=1
                continue
            q=hull
            owners|=other
            stack.pop(k)
            k=0
        packed.append((q,owners))
    return packed

def surface_paint(s):
    ids,t=model(s.parts,s.groups)
    patterns=shapes()
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-13)
    water=dict(zip(('554839','A2A29E','171D24'),WATER))
    eligible={i:g for g in GROUPS[:-1] for i in s.groups[g] if
              s.parts[i].get('id')=='701' and s.parts[i].find('color').get('hex') in
              ('788994','63727A',*water)}
    collar=json.loads((A.D/'Verification.json').read_text('utf8'))['ducts']
    protected={i for d in collar.values() for end in d['collars'] for i in end['parts']}
    # The ship's weather decks and edges are outside the paint inventory.
    color_before={i:s.parts[i].find('color').get('hex') for i,g in eligible.items()
                  if g!='Anchor Recesses' and i not in protected}
    labels=paint_labels(patterns)
    faces={}
    count=np.zeros((max(eligible)+1,3),dtype=np.int32)
    for side in (1.,-1.):
        _,owner,_=raster(t,side)
        faces[side]=owner
        ok=(owner>=0)&(side*n[owner,0]>.008)
        for code in range(3):
            each=ids[owner[ok&(labels==code)]]
            each=each[each<len(count)]
            count[:,code]+=np.bincount(each,minlength=len(count))
        for k in np.unique(owner[ok]):
            i=int(ids[k])
            if i in eligible and eligible[i]=='Anchor Recesses' and i not in protected and abs(n[k,1])<.96:
                color_before[i]=s.parts[i].find('color').get('hex')
    direct={}
    arch=np.asarray(STERN_BLUE)
    for i,old in color_before.items():
        if eligible[i]=='Stern Hull' and old not in water:
            vv=R.geom(s.parts[i])[0]
            y,z=vv[:,1],vv[:,2]
            if z.max()<-59.8 and y.min()>=.3188 and np.all(y<=np.interp(z,arch[:,0],arch[:,2])+1e-5):
                direct[i]=NAVY
                continue
        got=count[i]
        code=int(np.argmax(got))
        if code and old not in water and got[code]>=4 and got.sum()-got[code]<=max(2,.018*got[code]):
            if R.geom(s.parts[i])[0][:,1].min()>=.3188:
                direct[i]=NAVY if code==1 else SLATE
    papers=[]
    world=[]
    pxy=t[:,:,1:]
    minxy,maxxy=pxy.min(1),pxy.max(1)
    contents=defaultdict(list)
    for sign,owner in faces.items():
        counts=np.bincount(owner[owner>=0],minlength=len(t))
        complete_stern=(t[:,:,2].mean(1)<-59.8)
        good=np.flatnonzero((counts>0)&(sign*n[:,0]>.008)&((abs(n[:,1])<.88)|complete_stern))
        for k in good:
            i=int(ids[k])
            if i not in color_before or color_before[i] in water or i in direct:
                continue
            baseline=pxy[k]
            last=[]
            aa=t[k,0]
            transform=np.linalg.inv(np.stack([t[k,1,1:]-aa[1:],t[k,2,1:]-aa[1:]],axis=1))
            plane=transform.T@(t[k,1:,0]-aa[0])
            shift=aa[0]-plane@aa[1:]
            for name,poly in patterns:
                if np.any(poly.max(0)<minxy[k]) or np.any(poly.min(0)>maxxy[k]):
                    continue
                hit=clean(R.intersect(baseline,poly))
                if R.area(hit)<.003:continue
                queue=[hit]
                for shade,other in last:
                    if shade!=name:
                        queue=[p for q in queue for p in subtract(q,other)]
                key=(sign,eligible[i],name,*np.round(np.r_[plane,shift],7))
                for q in queue:
                    q=clean(q)
                    if R.area(q)>=.003:
                        contents[key].append((q,{i}))
                last.append((name,hit))
    for key,patches in contents.items():
        sign,g,col,a,b,c=key
        d=np.array([sign,0.,0.])
        for q,owners in combine_plane(patches):
            p=np.c_[q@np.array([a,b])+c,q]
            for face in Q.faces(p):
                made=Q.plate(s,face+.0016*d,face-.008*d,g,col,
                             'Thin UV-fitted hull-side camouflage based on the native face')
                for instance in made:
                    s.parts[instance].set('ignorePhysics','true')
                papers.extend(made)
                world.extend([sorted(owners)]*len(made))
    for i,old in color_before.items():
        e=s.parts[i].find('color')
        e.set('hex',direct.get(i,water.get(old,ABOVE)))
        s.changed[int(i)]='Apply side paint sampled from the hull base-color texture'
    return {'recolored':{int(i):c for i,c in color_before.items()},
            'solid_shade_panels':direct,'skin':papers,'substrate':world,
            'texture':str(SOURCE_TEX),'texture_sha256':A.digest(SOURCE_TEX),
            'palette':[ABOVE,*WATER,NAVY,SLATE]}

def render_paint(base,out,path):
    t,uv=source()
    tex=np.array(Image.open(SOURCE_TEX).convert('RGB'))
    data=[]
    for sign in (1,-1):
        src,own,q=raster(t,sign,uv)
        ij=np.rint(np.mod(q*[1,-1],1)*[tex.shape[1]-1,tex.shape[0]-1]).astype(int)
        pixels=tex[ij[:,:,1],ij[:,:,0]]
        pixels[own<0]=BG
        data.append((f'OBJ UV side {sign:+d}',pixels))
        for stage,tag in ((base,'V26'),(out,'V27')):
            _,parts,groups=R.read(stage)
            ids,faces=model(parts,groups)
            _,o,_=raster(faces,sign)
            fills=np.array([[int(parts[i].find('color').get('hex')[j:j+2],16) for j in (0,2,4)] for i in ids])
            img=np.tile(BG,(H,W,1)).astype(np.uint8)
            img[o>=0]=fills[o[o>=0]]
            data.append((f'{tag} side {sign:+d}',img))
    view(path,data)




