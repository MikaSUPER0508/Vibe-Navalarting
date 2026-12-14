from build_v32 import D, BASE, INTERMEDIATE, MODEL, PATH, R, N, S, ET, np, json, groups
from hydro_v32 import curve, report, stats, density, vector, TARGET, WATER, F

HULLS=('Hull Midbody','Stern Hull','Bow Hull')
STEPS=.001


def new_pivot(part,up):
    sc=vector(part,'scale')
    rotation=N.rotation(part.find('rotation'))
    pos=part.find('position')
    y=float(pos.get('y'))
    pos.set('y',N.fmt(y+up,8))
    new_y=float(pos.get('y'))
    shift=(np.array([0,new_y-y,0]) @ rotation)/sc
    v=part.find('vertexData')
    for k in N.PRE:
        for c,delta in zip('xyz',shift):
            if abs(delta)>1e-11:
                v.set(k+c,N.fmt(float(v.get(k+c))-delta,8))


def displacement_at(y,v):
    order=np.argsort(y,kind='stable')
    u,v=y[order],v[order]
    knots=[]
    for t,x in zip(u,v):
        if x<=0:
            continue
        if knots and abs(t-knots[-1][0])<F(.001):
            knots[-1][1]=F(knots[-1][1]+x)
        else:
            knots.append([t,x])
    yh,ve=np.array(knots).T
    return float(np.interp(WATER,yh,np.cumsum(ve,dtype=F)))


def shift_for_waterline(parts,ids):
    orig=np.array([F(p.find('position').get('y')) for p in parts.values()])
    v=np.array([stats(p)[1] for p in parts.values()])
    mark=np.array([i in ids for i in parts])
    lo,hi=0.,3.
    assert displacement_at(orig,v)>TARGET>displacement_at(orig+hi*mark,v)
    for _ in range(42):
        mid=(lo+hi)*.5
        current=displacement_at((orig+mid*mark).astype(F),v)
        if current>TARGET:
            lo=mid
        else:
            hi=mid
    dy=(lo+hi)*.5
    for i in ids:
        new_pivot(parts[i],dy)
    return dy


def armor_int(part,armor):
    part.find('armor').set('value',str(int(armor)))


def balance_mass(parts,hull):
    weights0={i:stats(p) for i,p in parts.items()}
    other=sum(float(m) for i,(m,v) in weights0.items() if i not in hull)
    vol=sum(float(weights0[i][1]) for i in hull)
    base=int(np.floor((float(TARGET)-other)/(vol*.008)))
    assert 13<=base<100,(base,other,vol)
    for i in hull:
        armor_int(parts[i],base)

    def centered(i):
        v,_=N.mesh(parts[i])
        return abs(v[:,0].max()+v[:,0].min())<.003 and np.ptp(v[:,0])>.024

    picked=[i for i in hull if centered(i)]
    current=np.array([stats(p)[0] for p in parts.values()])
    order={i:j for j,i in enumerate(parts)}
    needed=float(TARGET)-float(np.cumsum(current,dtype=F)[-1])
    changed=[]
    for i in sorted(picked,key=lambda i:-weights0[i][1]):
        alt=F(weights0[i][1]*density(base+1))
        index=order[i]
        unit=float(alt)-float(current[index])
        if unit<=needed and unit>.011:
            current[index]=alt
            armor_int(parts[i],base+1)
            needed-=unit
            changed.append(i)

    real=float(np.cumsum(current,dtype=F)[-1])
    fine=[i for i in picked if .012<=weights0[i][1]<10.0]
    assert len(fine)>=2
    rank=None
    original_armor={i:int(parts[i].find('armor').get('value')) for i in fine}
    for i in fine:
        j=order[i]
        for delta in (-2,-1,1,2,3):
            a=original_armor[i]+delta
            if a<13:
                continue
            val=F(weights0[i][1]*density(a))
            diff=abs(float(TARGET)-real-(float(val)-float(current[j])))
            if diff>.012:
                continue
            old=current[j]
            current[j]=val
            result=float(np.cumsum(current,dtype=F)[-1])
            current[j]=old
            trial=(abs(result-float(TARGET)),abs(delta),i,a)
            if rank is None or trial<rank: rank=trial
    if rank is not None and rank[0]<abs(real-float(TARGET)):
        _,_,i,a=rank
        armor_int(parts[i],a)
    mass=float(curve(parts)[0])
    assert abs(mass-float(TARGET))<=.021,mass
    return base


def tune():
    assert S.digest(BASE)==S.digest(PATH)
    root=ET.parse(INTERMEDIATE).getroot()
    ship= root.find('ship')
    p={int(e.get('instanceId')):e for e in ship.findall('part')}
    names=S.group_ids(ship)
    ids={i for n in HULLS for i in names[n] if p[i].get('id')=='701' and p[i].get('ignorePhysics') is None}
    before=report(p)
    dy=shift_for_waterline(p,ids)
    armor=balance_mass(p,ids)
    ET.ElementTree(root).write(MODEL,encoding='utf-8',xml_declaration=True)
    _,readback,_=R.read(MODEL)
    final=report(readback)
    assert abs(final['waterline_difference_m'])<.0004 and abs(final['mass_t']-3500)<.022, final
    # Verify template-defined marks on real exterior polygons.
    band=[N.mesh(readback[i])[0] for n in HULLS for i in names[n]
          if readback[i].get('id')=='701' and readback[i].find('color').get('hex')=='ADABA8']
    edge=np.array([v[:,1].min() for v in band])
    assert int(np.sum(np.abs(edge-float(WATER))<.001))>=20,(len(edge),edge)
    info={'sha256':S.digest(MODEL),'intermediate_sha256':S.digest(INTERMEDIATE),
          'source_sha256':S.digest(BASE),'physics_before':before,'physics_after':final,
          'painted_waterline':'lower edge of the light grey stripe',
          'stripe_sections_at_target':int(np.sum(np.abs(edge-float(WATER))<.001)),
          'hull_pivot_offset_m':dy,'hull_regular_armor_mm':armor,
          'tuned_part_ids':sorted(ids),'in_game_checked':False}
    (D/'Hydrostatics.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    print(len(ids),'pieces',dy,'pivot; base armor',armor,final,flush=True)

if __name__=='__main__':tune()

