from survey_v28 import *
from paint_v27 import ABOVE,NAVY,SLATE,band,combine_plane,clean
from collections import defaultdict
from validate_v8 import exterior

SCREEN='767673'
CAP='252A2F'

def paint(s,i,col,why):
    e=s.parts[i].find('color')
    if e.get('hex')!=col:
        e.set('hex',col)
        s.changed[i]=why

def anchor_interior(s):
    book=json.loads((A.D/'Verification.json').read_text('utf8'))['ducts']
    bores=[]
    collars=[]
    for entry in book.values():
        bores.append(entry['id'])
        collars.extend(i for c in entry['collars'] for i in c['parts'])
    # The rounded pocket walls are separate from the large fairing plates on
    # the fore shoulder; paint the inset pocket and do both rings and tube.
    reserved=set(collars)|set(bores)
    use=groups['Bow Hull']+groups['Anchor Recesses']
    hull=V.cat(prior,use)
    pockets=[]
    for i in groups['Anchor Recesses']:
        if i in reserved or prior[i].get('id')!='701':
            continue
        v,f=R.geom(prior[i])
        x,y,z=v.mean(0)
        if not (58.64<z<62.49 and 3.74<y<5.28 and abs(x)<2.73 and v[:,2].max()<63.12):
            continue
        front=exterior(np.array([[y,63.26]]),hull,np.sign(x) or 1.)[0]
        back=exterior(np.array([[y,58.5]]),hull,np.sign(x) or 1.)[0]
        fair=np.interp(z,[58.5,63.26],[back,front])
        if np.isfinite(fair) and abs(x)<fair-.040:
            pockets.append(i)
    for i in [*bores,*collars,*pockets]:
        paint(s,i,NAVY,'Deep blue along all anchor tube and pocket faces')
    return {'tubes':bores,'collars':collars,'pocket_panels':pockets,'color':NAVY}

def stripes():
    # Rows come from the UV side projectors. Adjacent shades meet at their
    # shared height, including the slanted color division on the aft stack.
    return {
        'front_funnel':[(NAVY,band([(6.55,10.00,12.4),(7.72,9.20,12.4),(8.83,7.68,12.4),
                                  (9.65,6.17,12.4),(11.98,5.83,12.4)]))],
        'aft_funnel':[
            (SLATE,band([(-27.70,5.90,12.),(-26.15,6.30,11.91),(-25.2,7.55,9.74),
                         (-24.4,8.0,9.28),(-23.60,8.61,8.83),(-23.35,8.68,8.70)])),
            (NAVY,band([(-25.2,9.74,12.4),(-24.4,9.28,12.4),(-23.6,8.83,12.4),
                        (-22.6,8.16,12.4),(-21.70,7.55,12.4),(-19.9,6.64,12.4)]))],
        'aft_body':[(SLATE,band([(-39.1,4.63,6.031),(-35.5,4.61,6.031),(-34.0,4.38,6.031),
                                (-32.16,3.67,6.031),(-30.7,3.57,6.031),
                                (-29.5,4.02,6.031),(-28.1,4.86,6.031),
                                (-26.18,6.01,6.031)]))],
        'bridge':[
            (SLATE,band([(17.74,3.53,3.55),(20.,3.53,4.66),(22.1,3.55,5.30),
                         (24.2,3.82,5.94),(25.5,4.77,6.56),(27.25,5.66,7.34),
                         (29.50,6.29,7.51),(31.02,6.86,7.92),(31.5,7.34,7.90)])),
            (NAVY,band([(9.21,5.87,5.89),(10.90,5.19,6.02),(12.80,4.73,6.15),
                        (14.8,3.68,5.82),(16.55,3.45,4.75),(17.78,3.45,3.46)])),
            (NAVY,band([(14.4,6.62,8.13),(16.4,6.88,8.47),(18.6,7.69,9.51),
                        (20.55,8.48,10.52),(22.17,9.06,11.58),
                        (23.54,9.54,12.29),(24.63,9.72,12.81)])),
        ],
    }

def orientation(p):
    return float(np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1)))

def cut(poly,a,b,side):
    if len(poly)<3:
        return np.empty((0,3))
    edge=b-a
    d=side*(edge[0]*(poly[:,2]-a[1])-edge[1]*(poly[:,1]-a[0]))
    q=[]
    for j,v in enumerate(poly):
        k=j-1
        if (d[j]>=-1e-8)!=(d[k]>=-1e-8):
            q.append(poly[k]+(v-poly[k])*(d[k]/(d[k]-d[j])))
        if d[j]>=-1e-8:
            q.append(v)
    return np.asarray(q).reshape(-1,3)

def clipped(subject,zone):
    sense=1 if orientation(zone)>0 else -1
    result=subject
    for a,b in zip(zone,np.roll(zone,-1,axis=0)):
        result=cut(result,a,b,sense)
        if len(result)<3:break
    return result

def erase_mask(subject,zone):
    sense=1 if orientation(zone)>0 else -1
    result=[]
    body=subject
    for a,b in zip(zone,np.roll(zone,-1,axis=0)):
        q=cut(body,a,b,-sense)
        if len(q)>=3:result.append(q)
        body=cut(body,a,b,sense)
        if len(body)<3:
            break
    return result

def mid_patterns(ids):
    codes={}
    for k in ('midfront3','midback3'):
        f=meta['funnels'][k]
        side=f['ids'][:f['stations']]
        codes.update({i:'front_funnel' if k=='midfront3' else 'aft_funnel' for i in side})
    for i in ids:
        if i in codes:continue
        v=R.geom(prior[i])[0]
        if i in T.v26['aft']['structure']:
            codes[i]='aft_body'
        elif v[:,2].min()>4.0 and v[:,2].max()<39.4 and v[:,1].max()<13.0:
            codes[i]='bridge'
    return codes

def upper_paint(s,all_ids):
    aft_shield=set(T.v26['aft']['wall'])
    aft_cabin=T.v25['aft']['cabin'][0]
    screened=set(range(10181,10199))
    rib_data=json.loads((D.parent/'Grozovoi_V27'/'Build.json').read_text('utf8'))['ribs']
    ribs={i for rec in rib_data for i in rec['ids']}
    wind_faces={i for row in T.v25['wind'] for band in row for i in band}
    candidate={i for i in all_ids if prior[i].find('color').get('hex') in ('788994','647782')
               and i not in screened}
    codes=mid_patterns(candidate)
    paints=stripes()
    basecols={}
    direct=0
    film=[]
    planes=defaultdict(list)
    ids=np.array(sorted(all_ids))
    mesh={i:R.geom(prior[i]) for i in ids}
    boxes=np.array([[mesh[i][0].min(0),mesh[i][0].max(0)] for i in ids])

    def buried(i,cent,normal):
        point=cent+.002*normal
        nearby=np.flatnonzero((ids!=i)&np.all(point>=boxes[:,0]-1e-8,axis=1)&
                                             np.all(point<=boxes[:,1]+1e-8,axis=1))
        for j in nearby:
            v,f=mesh[ids[j]]
            hits=N.ray_hits(point,normal,v[f])
            if len(hits):
                distinct=hits[np.r_[True,np.diff(hits)>1e-6]]
                if len(distinct)%2:
                    return True
        return False

    for i in sorted(candidate):
        boss=s.parts[i]
        code=codes.get(i)
        col=SCREEN if i in aft_shield else SLATE if i==aft_cabin else ABOVE
        paints_here=paints.get(code,[]) if boss.get('id')=='701' and i not in ribs|wind_faces else []
        v,f=mesh[i]
        if paints_here:
            lo,hi=v[:,1:].min(0),v[:,1:].max(0)
            zones=[(color,p) for color,ps in paints_here for p in ps
                   if np.all(p.max(0)>=lo-1e-5) and np.all(p.min(0)<=hi+1e-5)]
            painted=[]
            area=defaultdict(float)
            if zones:
                for face in v[f]:
                    normal=B.normal(face[None])[0]
                    norm=np.linalg.norm(normal)
                    if norm<1e-6:continue
                    normal/=norm
                    if abs(normal[1])>.70 or buried(i,face.mean(0),normal):continue
                    covered=0.
                    masks=[]
                    for color,mask in sorted(zones,key=lambda p:p[0]):
                        if color==col:continue
                        cl=clipped(face,mask)
                        if A.H.area(cl)<.007:continue
                        fragments=[cl]
                        for used,other in masks:
                            if used!=color:
                                fragments=[q for p in fragments for q in erase_mask(p,other)]
                        for q in fragments:
                            a=A.H.area(q)
                            if a<.007:continue
                            area[color]+=a
                            covered+=a
                            painted.append((color,q,normal))
                        masks.append((color,mask))
                    area[col]+=max(0.,A.H.area(face)-covered)
            if painted:
                outer=max(area,key=area.get)
                if outer!=col and area[outer]>=.96*sum(area.values()):
                    col=outer
                    direct+=1
                else:
                    for color,q,normal in painted:
                        ax=int(np.argmax(abs(normal)))
                        dims=[k for k in range(3) if k!=ax]
                        plane=np.r_[normal,normal@q[0]].round(7)
                        clamp=clean(q[:,dims])
                        if R.area(clamp)>=.006:
                            planes[(color,ax,*plane)].append((clamp,{i}))
        paint(s,i,col,'Upper works color fitted to the source UV palette')
        basecols[i]=col

    for key,group in planes.items():
        color,ax,*params=key
        normal=np.array(params[:3])
        plane=params[3]
        dims=[k for k in range(3) if k!=ax]
        for v,owners in combine_plane(group):
            q=np.zeros((len(v),3))
            q[:,dims]=v
            q[:,ax]=(plane-q@normal)/normal[ax]
            for face in Q.faces(q):
                chosen=Q.plate(s,face+.00065*normal,face-.0055*normal,
                               GROUP,color,'Follow OBJ upper-works camouflage boundary')
                for m in chosen:
                    s.parts[m].set('ignorePhysics','true')
                film.extend({'id':m,'backing':sorted(owners)} for m in chosen)
    for f in meta['funnels'].values():
        k=f['stations']
        for i in f['ids'][k:4*k]:
            paint(s,i,CAP,'Original dark cowl in the OBJ palette')
    return {'painted':basecols,'direct_shape_match':direct,'color_panels':film,
            'skipped_platform_shields':sorted(screened&set(all_ids)),
            'palette':[ABOVE,NAVY,SLATE,SCREEN,CAP]}
