from collections import Counter
from revise_armor import (
    D, INPUT, LIVE, MODEL, UPPER, LOWER, FRONT, REAR, HIGH, LOW, LEFT, RIGHT,
    SIDE_DEPTH, DECK_DEPTH, END_DEPTH, STOCK, native, np, ids, load, model,
    mass_table, rows, as_report, digest, json,
)
from upgrade import groups, signature
from verify_box import joined_section, cut, seam
from verify_lower import fit_internal
from trim_lower import hull_skin, safe_width
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon
import trim


def stations(cells, mesh):
    counts = 0
    for pieces in cells:
        v = [mesh[i][0] for i in pieces]
        aft = max(a[REAR,2].max() for a in v)
        fore = min(a[FRONT,2].min() for a in v)
        assert aft<fore
        ts = [mesh[i][0][mesh[i][1]] for i in pieces]
        for z in np.linspace(aft+.15*(fore-aft),fore-.15*(fore-aft),5):
            section = joined_section(ts,z)
            assert section.geom_type=='Polygon' and sum(Polygon(r).area>1e-6 for r in section.interiors)==1, (z,pieces)
            counts += 1
    return counts


def armor_check(b,p,m,upper,lower):
    boxes = [[],[]]
    used = set()
    last_side,last_deck = {},{}
    greatest_seam, greatest_outer = 0.,0.
    max_thickness_error = 0.
    all_armor = Counter()
    all_decks = []
    all_caps = []
    for n,(h,l) in enumerate(zip(upper['bands'],lower['extension'],strict=True)):
        panels = [h['sides'][k] for k in ('upper','lower')]+[r['side'] for r in l['added']]
        for j,pair in enumerate(panels):
            for ix,i in enumerate(pair):
                outer,inner = (LEFT,RIGHT) if ix==0 else (RIGHT,LEFT)
                w,_ = m[i]
                old,_ = native.mesh(b.old[i])
                greatest_outer = max(greatest_outer,seam(w[outer],old[outer]))
                key = (j,ix)
                if key in last_side:
                    greatest_seam = max(greatest_seam,seam(last_side[key],w[REAR]))
                last_side[key] = w[FRONT]
                if j:
                    high = m[panels[j-1][ix]][0]
                    ok = np.isin(HIGH,outer) if j==2 else np.ones(4,bool)
                    greatest_seam = max(greatest_seam,seam(w[HIGH[ok]],high[LOW[ok]]))
                dx = abs(w[outer,0]-w[inner,0])
                max_thickness_error = max(max_thickness_error,float(abs(dx-SIDE_DEPTH).max()))
                used.add(i)
        for j,(i,k,rim) in enumerate(((h['roof'],0,HIGH),(h['floor'],1,LOW),(l['added'][-1]['floor'],5,LOW))):
            w,_ = m[i]
            v0,v1 = (m[k][0] for k in panels[k])
            greatest_seam = max(greatest_seam,seam(w[rim[[0,2]]],v1[rim[[1,3]]]),
                                seam(w[rim[[1,3]]],v0[rim[[0,2]]]))
            if j in last_deck:
                greatest_seam = max(greatest_seam,seam(last_deck[j],w[REAR]))
            last_deck[j] = w[FRONT]
            max_thickness_error = max(max_thickness_error,float(abs((w[HIGH,1]-w[LOW,1])-DECK_DEPTH).max()))
            all_decks.append(i)
        cap_entries = [(i,next(j for j,k in enumerate(('upper','lower'))
                              if upper['added'][str(i)]['tier']==k),upper['added'][str(i)]['fore'])
                       for i in h['bulkheads']]
        cap_entries += [(i,j+2,lower['added'][str(i)]['fore']) for j,q in enumerate(l['added']) for i in q['bulkheads']]
        for i,layer,fore in cap_entries:
            w,f = m[i]
            rim,op = (FRONT,REAR) if fore else (REAR,FRONT)
            d = abs(w[rim,2]-w[op,2])
            max_thickness_error = max(max_thickness_error,float(abs(d-END_DEPTH).max()))
            for ix,side in enumerate((RIGHT,LEFT)):
                indices = rim[np.isin(rim,side)]
                if layer==2:
                    indices = indices[~np.isin(indices,HIGH)]
                panel = m[panels[layer][ix]][0]
                greatest_seam = max(greatest_seam,seam(panel[indices],w[indices^1]))
            direction = np.array([0.,0.,1. if fore else -1.])
            for y in (.2,.5,.8):
                for x in (.15,.5,.85):
                    a,c,d,e = w[rim]
                    target = ((1-x)*a+x*c)*(1-y)+((1-x)*d+x*e)*y
                    hits = native.ray_hits(target-.3*direction,direction,w[f])
                    assert len(hits)>=2 and abs(hits.max()-hits.min()-END_DEPTH)<.0005,(i,hits)
            all_caps.append(i)
        boxes[0].append([*panels[0],*panels[1],h['roof'],h['floor']])
        boxes[1].append([i for pair in panels[2:] for i in pair]+[h['floor'],l['added'][-1]['floor']])
    plate_ids = used|set(all_decks)|set(all_caps)
    for i in plate_ids:
        grade = int(p[i].find('armor').get('value'))
        assert p[i].get('ignorePhysics') is None
        if i in all_decks:
            assert grade==76
        else:
            assert grade==int(b.old[i].find('armor').get('value'))
        all_armor[grade] += 1
    assert len(all_decks)==96 and len(all_caps)==24 and len(plate_ids)==504
    assert greatest_seam<=.001 and greatest_outer<1e-6 and max_thickness_error<1e-6
    vol0 = sum(native.volume(*native.mesh(b.old[i])) for i in plate_ids)
    vol1 = sum(native.volume(*m[i]) for i in plate_ids)
    return dict(plates=len(plate_ids),horizontal=len(all_decks),transverse=len(all_caps),
                 nominal_armor=dict(all_armor),actual_volume_before_m3=vol0,actual_volume_after_m3=vol1,
                 verified_sections=sum(stations(group,m) for group in boxes),largest_shared_seam_mm=greatest_seam*1e3,
                 max_outer_movement_mm=greatest_outer*1e3,max_plate_dimension_error_mm=max_thickness_error*1e3)


def check_trim(b,p,m,doc,lower):
    sides = [b.mesh[int(i)] for i,q in lower['added'].items()
             if q['group']=='Underwater hull' and q['kind']=='side']
    t = np.concatenate([hull_skin(b),*sides])
    data = doc['trim']
    result = as_report(rows(p,mass_table(p),[]))
    assert data['after']==result
    tank,weight = [],[]
    for i in data['reused_tanks']:
        v,f = m[i]
        old = native.mesh(b.old[i])[0]
        assert np.max(abs(v[:,1:]-old[:,1:]))<.000002
        assert p[i].get('ignorePhysics')=='true'
        tank.append(fit_internal(t,v))
    for i in data['reused_ballast']:
        v,_ = native.mesh(p[i])
        lo,hi = v.min(0),v.max(0)
        assert p[i].get('ignorePhysics')=='true'
        weight.append(min(safe_width(t,y,z)-max(abs(hi[0]),abs(lo[0]))
                          for y in np.linspace(lo[1],hi[1],7) for z in np.linspace(lo[2],hi[2],39)))
    assert min(tank+weight)>.09,(min(tank),min(weight))
    assert 19999.99<=result['mass_t']<=20000.
    assert abs(result['static_waterline_y_m'])<.0003
    assert result['mass_minus_buoyancy_m'][1]<-.24
    return dict(**data,min_tank_to_shell_m=float(min(tank)),min_ballast_to_shell_m=float(min(weight)))


def preview(b,p,m,upper,lower,report):
    z = 29.
    idx = next(j for j,x in enumerate(upper['bands']) if x['z_lo']<z<x['z_hi'])
    a,q = upper['bands'][idx],lower['extension'][idx]
    ordered = ([i for v in a['sides'].values() for i in v]+[a['roof'],a['floor']]
               +[i for r in q['added'] for i in r['side']]+[q['added'][-1]['floor']])
    horizontal = {a['roof'],a['floor'],q['added'][-1]['floor']}
    background = '#18202B'
    palette = {100:'#75A9CE',140:'#7BBEA9',152:'#D6AE6B',175:'#DB9B5C',200:'#DF6B5C',76:'#A7C7EC'}
    out = Image.new('RGB',(1360,780),background)
    d = ImageDraw.Draw(out)
    title = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',27)
    sub = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',18)
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    d.text((32,20),'USS CGN-42 Alaska   /   20,000 t armour revision',fill='white',font=title)
    for row,previous in enumerate((True,False)):
        y = 81+row*303
        d.text((31,y),('INPUT  |  200 mm physical plating' if previous
            else '20,000 t REVISION  |  40 mm physical plating, 76 mm horizontal armour'),fill='white',font=sub)
        for i in ordered:
            part = b.old[i] if previous else p[i]
            v,f = native.mesh(part)
            shape = cut(v[f],z)
            if shape.is_empty:
                continue
            points = [(680+x*44,y+202-v*31) for x,v in shape.exterior.coords]
            d.polygon(points,fill=palette[int(part.find('armor').get('value'))])
        d.line((100,y+202,1250,y+202),fill='#758898',width=1)
        d.text((34,y+186),'Y = 0',fill='#A9BAC9',font=font)
        d.text((31,y+283),'Transverse section at Z = +29 m',fill='#B8C9D5',font=font)
    result = report['trim']['after']
    d.rounded_rectangle((31,708,1329,760),radius=10,fill='#273544')
    d.text((50,723),f"{result['mass_t']:,.2f} t     |     Waterline Y = 0.000 m     |     Centre of mass 0.255 m below buoyancy",
           fill='white',font=font)
    out.save(D/'Preview.png')


def main():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = model.Ship()
    t,p = load(MODEL)
    doc = json.loads((D/'Build.json').read_text('utf-8'))
    assert digest(INPUT)==digest(LIVE)==doc['input_sha256'] and digest(MODEL)==doc['sha256']
    upper = json.loads((UPPER/'Build.json').read_text('utf-8'))
    lower = json.loads((LOWER/'Build.json').read_text('utf-8'))
    funnel = lower['evidence']['funnel']
    removed = set(map(int,doc['removed']))
    assert removed==set(funnel['box'])==b.old.keys()-p.keys()
    assert all(signature(b.old[i])==signature(p[i]) for i in funnel['components'])
    assert p.keys()<=b.old.keys()
    assert {i for i in p if signature(p[i])!=signature(b.old[i])}==set(map(int,doc['changed']))
    final_groups = groups(t.find('ship'))
    for name,g in b.groups.items():
        assert ids(final_groups[name])==[i for i in ids(g) if i not in removed]
    mesh = {}
    for i,q in p.items():
        if q.get('id')!='701':
            continue
        v,f = mesh[i] = native.mesh(q)
        a,c,d = np.moveaxis(v[f[:2]],1,0)
        assert np.cross(c-a,d-a)[:,2].min()>0 and v[:4,2].mean()>v[4:,2].mean(),i
    data = armor_check(b,p,mesh,upper,lower)
    result = dict(input_sha256=digest(INPUT),sha256=digest(MODEL),parts=len(p),
                  checked_701=len(mesh),armor=data,removed_funnel_box=sorted(removed),
                  funnel_modules=funnel['components'],trim=check_trim(b,p,mesh,doc,lower),game_load='Unverified')
    preview(b,p,mesh,upper,lower,result)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    main()
