from build_v25 import *
from stem_v25 import Y0,Y1,Z0,stop
from validate_v8 import exterior
from verify_v18 import shell_meshes,duct_checks

_,before,g0=R.read(BASE)
_,parts,groups=R.read(OUT)
data=json.loads((D/'Build.json').read_text('utf8'))
mesh={i:R.geom(p) for i,p in parts.items()}
tol=.001

def triangles(ids):
    return V.cat(parts,ids)

def under(points,ids):
    return exterior(np.asarray(points),triangles(ids)[:,:,[1,0,2]],1.)

def plats():
    fg=data['fore']; mid=data['middle']; aft=data['aft']
    report={}
    for k,fids,walls,y in [
        ('bridge',fg['planks'],range(10130,10153),10.5455),
        ('middle',mid['floor'],range(10181,10199),6.053),
        ('aft',aft['floor'],old_aft['aft_upper_shell'],6.003)]:
        deck=triangles(fids)
        for i in fids:
            assert abs(np.ptp(mesh[i][0][:,1])-.05)<1e-6,i
        limits=[float(mesh[i][0][:,1].min()) for i in walls]
        assert max(abs(np.array(limits)-y))<.00001
        feet=np.concatenate([mesh[i][0][abs(mesh[i][0][:,1]-y)<1e-5] for i in walls])
        e=A.H.distance(feet,deck)
        assert max(e)<tol,(k,max(e))
        report[k]={'floor_m':.05,'shield_foot_samples':len(feet),'max_gap_m':float(max(e))}
    assert min(under([[x,z] for x in (-2.85,0,2.85) for z in (16.,20.,24.35)],[10081]))>10.44
    web,=fg['stays']
    assert under([[0,14.282]],[web])[0]>10.440
    assert min(under([[x,z] for x in (-.35,.35) for z in (-31.7,-29.65)],aft['cabin'][:1]))>=8.235-1e-7
    assert min(under([[x,z] for x in (-.35,.35) for z in (-31.7,-29.65)],aft['cabin'][1:]))>=8.285-1e-7
    for i in aft['cabin'][1:]:
        assert abs(np.ptp(mesh[i][0][:,1])-.05)<1e-6
    for y,ids,ribs in [(10.5455,fg['planks'],fg['ribs']),(6.003,aft['floor'],prior['aft_gussets'])]:
        feet=np.concatenate([mesh[i][0][abs(mesh[i][0][:,1]-y)<1e-5] for i in ribs])
        assert max(A.H.distance(feet,triangles(ids)))<tol
    return report

def lip():
    wind=data['wind']
    assert len(wind)==15 and all(len(run)==2 and all(len(b)==1 for b in run) for run in wind)
    gaps=[]
    pairs=[(run[0][0],run[1][0]) for run in wind]
    pairs.extend((a[0],b[0]) for one,two in zip(wind,wind[1:]) for a,b in zip(one,two))
    for a,b in pairs:
        aa,bb=mesh[a][0],mesh[b][0]
        d=np.linalg.norm(aa[:,None]-bb,axis=2).min(1)
        matched=d[d<tol]
        assert len(matched)>=4,(a,b,d)
        gaps.extend(matched)
    assert {parts[i].find('color').get('hex') for row in wind for band in row for i in band}=={PAINT}
    return {'bands_in_each_section':2,'shared_faces':len(pairs),'max_gap_m':float(max(gaps))}

def bow():
    keys=('Bow Hull','Anchor Recesses')
    t0=V.cat(before,[i for g in keys for i in g0[g]])
    t1=triangles([i for g in keys for i in groups[g]])
    yy=np.linspace(Y0+.001,Y1-.001,241)
    yc=[np.full(401,y) for y in (Y0,Y1)]
    zc=[np.linspace(Z0+.001,stop(y)-.001,401) for y in (Y0,Y1)]
    rows=[(y,z,1e-5,0.) for y,z in zip(yc,zc)]
    rows.extend([(yy,np.full_like(yy,Z0),0.,1e-5),(yy,stop(yy),0.,1e-5)])
    seams=[]
    for y,z,dy,dz in rows:
        for sign in (-1.,1.):
            res=[exterior(np.c_[y+a*dy,z+a*dz],t1,sign) for a in (-1.,1.)]
            assert np.isfinite(res).all()
            e=np.sqrt((res[0]-res[1])**2+(2*dy)**2+(2*dz)**2)
            seams.extend(e)
    assert max(seams)<tol
    turns=[]
    for y in np.arange(Y0+.1,Y1-.05,.15):
        z=np.linspace(Z0+.01,stop(y)-.01,360)
        a=[exterior(np.c_[np.full(len(z),y),z],t,1.) for t in (t0,t1)]
        jumps=[np.degrees(np.diff(np.arctan(np.diff(x)/np.diff(z)))) for x in a]
        turns.append([float(np.linalg.norm(j)) for j in jumps])
    med=np.median(turns,axis=0)
    assert med[1]<med[0]
    for i in data['bow']['new']:
        v=mesh[i][0]
        assert np.linalg.norm(v[:,None]-v[None]*np.array([-1.,1.,1.]),axis=2).min(1).max()<tol,i
    return {'sampled_seams':len(seams),'largest_world_seam_m':float(max(seams)),
            'median_longitudinal_turn_norm_deg':dict(zip(('V24','V25'),med.tolist())),
            'full_width_cells':len(data['bow']['new'])}

def round_parts():
    ids=data['cylinders']
    for i,(x,z,y,floor) in zip(ids,[
          (0.,16.51,10.5455,data['fore']['planks']),(0.,-6.738,6.784,[10168]),
          (0.,14.282,10.5455,data['fore']['planks']),(0.,-20.015,6.003,data['aft']['floor'])]):
        p=parts[i]
        assert p.get('id')=='0' and abs(under([[x,z]],floor)[0]-y)<1e-6,(i,y)
        v=mesh[i][0]
        assert v[:,1].min()<y<v[:,1].max(),i
        assert float(p.find('data').get('upCurve'))==float(p.find('data').get('downCurve'))==1.
    return {'native_type_0':len(ids),'fitted_deck_seats':len(ids)}

def verify():
    assert A.digest(OUT)==data['output_hash'] and A.digest(LIVE)==SHA
    assert len(parts)==2200 and len(groups)==10 and len(parts)==len(ET.parse(OUT).find('ship').findall('part'))
    assert {int(i) for i in data['added']}==parts.keys()-before.keys()
    assert {int(i) for i in data['removed']}==before.keys()-parts.keys()
    assert not {i for row in prior['portholes'] for i in row['ids']}&parts.keys()
    assert all(p.get('id')!='1669' for p in parts.values())
    for k in g0.keys()-{'Upper Screens','Bow Hull','Anchor Recesses'}:
        assert groups[k]==g0[k] and all(ET.tostring(before[i])==ET.tostring(parts[i]) for i in g0[k]),k
    for g,ids in groups.items():
        assert len(set(ids))==len(ids) and set(ids)<=parts.keys(),g
    custom=[i for i,p in parts.items() if p.get('id')=='701']
    for i in custom:
        v,f=mesh[i]
        assert v[:4,2].mean()>v[4:,2].mean() and B.normal(v[N.F[:2]]).sum(0)[2]>0 and N.volume(v,f)>1e-9,i
    original=json.loads((A.D/'Verification.json').read_text('utf8'))
    shell=shell_meshes(parts,groups)
    original['bow_panels']=[i for g in ('Bow Hull','Deck','Deck Edges','Anchor Recesses') for i in groups[g] if i in shell]
    original['stern_panels']=[i for i in groups['Stern Hull'] if i in shell]
    g={k:v.copy() for k,v in groups.items()}
    g['Bow Anchors'].extend(i for i in parts if i not in g['Bow Anchors'] and parts[i].get('id') in ('894','1194'))
    bore=duct_checks(parts,original,shell,g)
    report={'source_v24':str(LIVE),'base_sha256':SHA,'sha256':data['output_hash'],'total':len(parts),
            'reference_obj':str(A.OBJ),'obj_sha256':A.SOURCE_HASH,
            'transform':'XYZ * 15 about OBJ origin','parts_701_verified':len(custom),'forward':'+Z',
            'platforms':plats(),'wind_deflector':lip(),'bow':bow(),'hawse_bores':bore,
            'cylinders':round_parts(),'game_load_checked':False}
    (D/'Verification.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('Passed',report['sha256'],len(parts),report['wind_deflector'],report['bow'])

if __name__=='__main__':
    verify()

