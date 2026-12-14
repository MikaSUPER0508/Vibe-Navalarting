from hashlib import sha256
import json

from build_v37 import D, INPUT, LIMIT, MODEL, STOCK
from survey_v37 import Image, ImageDraw, bytes_color, geometry, groups, ids, load, meshes, native, np, points, render_view, signature, world, xml_xyz
from edges_v36 import DeckEdges
from hydro_v37 import MASS_TABLE, as_report, custom_template, rows
from layout import normals, unit
from radar_v36 import wall_height
from study import uv_colors


def scene(parts, stock, children):
    normal={i:p for i,p in parts.items() if p.get('isCustomPart','').lower()!='true'}
    custom=parts.keys()-normal.keys()
    actual=meshes(normal,stock)
    assert actual.keys()==normal.keys(),normal.keys()-actual.keys()
    child_mesh=meshes(dict(enumerate(children)),stock)
    assert len(child_mesh)==len(children)
    previews=[(t,normal[i]) for i,t in actual.items()]
    for i in sorted(custom):
        p=parts[i];data=p.find('customPart')
        pivot=np.array([float(data.get('c'+ax)) for ax in 'xyz'])
        for n,t in child_mesh.items():
            previews.append((world(p,t-pivot),children[n]))
    return actual,previews


def hull_checks(b, old, parts):
    h={i:native.mesh(p)[0] for i,p in parts.items() if p.get('id')=='701'}
    forward=np.array(list(h.values()))
    diff=forward[:,:4,2].mean(1)-forward[:,4:,2].mean(1)
    assert diff.min()>0 and normals(forward[:,native.F[:2]].reshape(-1,3,3))[:,2].min()>0
    modified=[i for i in h.keys()&old.keys() if str(i) in b['changed'] and i not in (1486,1490,1491,1492)]
    error=max(float(np.linalg.norm(h[i]-native.mesh(old[i])[0],axis=1).max()) for i in modified)
    assert error<.001,error
    seam=float(np.linalg.norm(h[1485][:4]-h[1486][4:],axis=1).max())
    assert seam<.001,seam
    return dict(count=len(h),min_abcd_forward_m=float(diff.min()),compensated_world_drift_m=error,
                radar_support_neighbor_joint_m=seam)


def arrays(b, parts, actual, stock):
    v=points(stock['306']);out=[]
    for item in b['evidence']['radar']['faces']:
        i=item['id'];p=parts[i]
        a,c=item['face_indices'];surface=actual[b['evidence']['radar']['support']][a:c]
        norms=np.array([unit(n) for n in normals(surface)])
        frame=native.rotation(p.find('rotation'));loc=xml_xyz(p.find('position'))
        local=v*xml_xyz(p.find('scale'))
        delta=local[:,2]-wall_height(frame,loc,surface,local[:,:2])
        rim=(v[:,2]>.024)&(v[:,2]<.047)
        rear=v[:,2]<-.15
        visible=(v[:,2]>.185)&(v[:,2]<.21)
        assert p.get('id')=='306' and np.isfinite(delta).all()
        assert abs(norms[:,1]).max()<1e-6 and min(norms@frame[:,2])>.999999
        assert delta[rear].max()<0 and delta[rim].max()<.04 and delta[visible].min()>0
        out.append(dict(id=i,yaw_deg=float(p.find('rotation').get('y')),max_rim_standoff_m=float(delta[rim].max()),
                        minimum_visible_face_clearance_m=float(delta[visible].min())))
    return out


def fittings(b,parts,actual,stock):
    doors=[]
    for r in b['details']['doors']:
        i=r['id'];p=parts[i];s=points(stock[p.get('id')]);center=(s.max(0)+s.min(0))*.5
        center[2]=r['local_back_z'];face=np.asarray(r['point']);normal=np.asarray(r['normal'])
        at=world(p,center);d=float((at-face)@normal)
        alignment=float(native.rotation(p.find('rotation'))[:,2]@normal)
        assert -.013<d<.003 and alignment>.99998,(i,d,alignment)
        doors.append(dict(id=i,alignment=alignment,back_plane_offset_m=d))
    ladders=[]
    for r in b['details']['ladders']:
        i=r['id'];y=actual[i][...,1]
        assert max(abs(y.min()-r['low']),abs(y.max()-r['high']))<.001
        ladders.append(i)
    return doors,ladders


def belt_checks(b,parts,actual,stock):
    belt=b['evidence']['bridge_belt'];belts=belt['shell'];delta=[]
    for row in belts:
        for i,j in zip(row,row[1:]):
            a,c=(native.mesh(parts[x])[0] for x in (i,j))
            delta.extend(np.linalg.norm(a[:4]-c[4:],axis=1))
    for lo,hi in zip(belts,belts[1:]):
        for i,j in zip(lo,hi):
            a,c=(native.mesh(parts[x])[0] for x in (i,j))
            delta.extend(np.linalg.norm(a[[0,1,4,5]]-c[[2,3,6,7]],axis=1))
    for i,j in zip(belts[-1][1:],(1494,1495)):
        a,c=(native.mesh(parts[x])[0] for x in (i,j))
        delta.extend(np.linalg.norm(a[[0,1,4,5]]-c[[2,3,6,7]],axis=1))
    assert max(delta)<.001
    tilt=[];depth=[]
    for item in b['details']['bridge_panes']:
        i,host=item['id'],item['host'];p=parts[i]
        n=np.array(item['normal']);r=native.rotation(p.find('rotation'))
        tilt.append(float(np.degrees(np.arcsin(-n[1]))));assert r[:,2]@n>.999999
        point=np.array(item['point']);tris=actual[host]
        assert any(unit(m)@n>.999999 and abs((point-t[0])@n)<1e-6 for m,t in zip(normals(tris),tris))
        q=points(stock['5']);local=(q.max(0)+q.min(0))*.5;local[2]=q[:,2].min()
        depth.append(float((world(p,local)-point)@n))
    assert min(tilt)>2 and max(tilt)<18,(tilt,depth)
    assert max(abs(np.array(depth)+.003))<.001,depth
    return dict(solid_sections=sum(map(len,belts)),windows=len(tilt),window_outward_tilt_deg=[min(tilt),max(tilt)],
                max_shared_edge_distance_m=float(max(delta)))


def rails(b,parts,old,stock):
    field=DeckEdges(np.concatenate([native.mesh(parts[i])[0][native.F[8:10]] for i in b['evidence']['edge_deck_ids']]))
    measured=[];bad=[];errors=[]
    for r in b['details']['rails']:
        i=r['id'];p=parts[i];s=points(stock[p.get('id')]);bottom=s[s[:,1]<.001]
        at=world(p,bottom);y=field.field.y(at[:,0],at[:,2]);d=y-at[:,1]
        if not np.isfinite(d).all() or d.min()<-.016 or d.max()>.091:
            bad.append((i,r['variant'],int(np.isfinite(d).sum()),len(d),float(np.nanmin(d)),float(np.nanmax(d))))
        measured.extend(d[np.isfinite(d)].tolist())
        ends=world(p,[[0,0,s[:,2].min()],[0,0,s[:,2].max()]])
        errors.append(float(np.linalg.norm(ends-np.array(r['ends']),axis=1).max()))
    assert not bad,bad
    assert max(errors)<.003
    net=b['evidence']['rails']['prior_flight_net_ids']
    net_rows=b['details']['flight_net'];assert set(net)=={r['id'] for r in net_rows}
    angles=[];hinges=[]
    for r in net_rows:
        p=parts[r['id']];assert p.get('id')=='345'
        out=np.asarray(r['out']);axis=native.rotation(p.find('rotation'))[:,0]
        angles.append(float(np.degrees(np.arctan2(-axis[1],axis@out))))
        anchor=np.array(r['hinge_local']);actual=world(p,anchor)
        hinges.append(float(np.linalg.norm(actual-world(old[r['id']],anchor))))
    assert max(abs(np.array(angles)-10.))<.0001 and max(hinges)<.001
    return dict(added_deck_sections=len(b['details']['rails']),max_connection_error_m=max(errors),
                footing_embed_range_m=[min(measured),max(measured)],stock_safety_nets=len(net),
                flight_net_inward_slope_deg=[min(angles),max(angles)],flight_net_mount_drift_m=max(hinges))


def render(previews):
    m=np.concatenate([t for t,_ in previews]);col=np.concatenate([np.tile(bytes_color(p),(len(t),1)) for t,p in previews])
    views=[('Bridge wings / window frames / front SPY-1', [.88,.33,.82],[0,21,15],[12,7],39),
           ('Aft passage / fixtures and approach lights',[.43,.31,-1],[.5,8.7,-60],[12,5.2],38),
           ('Upper works / radial aerial / ladders',[-.82,.55,-.52],[-2,22.0,-2],[18,10.5],28),
           ('Deckhouse / four equipment lockers',[-.54,.87,-1],[0.,18.8,-5.6],[11,6],45)]
    panels=[(title,render_view(m,col,np.array(eye),np.array(center),half,px)) for title,eye,center,half,px in views]
    cols=(panels[:2],panels[2:]);widths=[max(im.width for _,im in q) for q in cols]
    board=Image.new('RGB',(sum(widths)+8,max(sum(im.height+25 for _,im in q) for q in cols)),'#18202B')
    draw=ImageDraw.Draw(board)
    for x,p in zip((0,widths[0]+8),cols):
        y=0
        for title,im in p:
            draw.text((x+8,y+5),title,fill='white');board.paste(im,(x,y+25));y+=im.height+25
    board.save(D/'Preview.png')
    return m,col


def bridge_comparison(m,col,stock,old):
    view=np.array([.89,.23,.75]);center=np.array([0,22.64,16.1]);axes=[6.9,2.25];scale=52
    objects,_,t,_=geometry()
    texture=uv_colors(objects[2],'usn_cgn_alaska_tx.jpg')
    own=meshes(old,stock)
    old_m=np.concatenate(list(own.values()))
    old_c=np.concatenate([np.tile(bytes_color(old[i]),(len(tri),1)) for i,tri in own.items()])
    panels=[]
    for name,tri,palette in [('Source OBJ / 68.81x',t,texture),('V3.6 / before',old_m,old_c),('V3.7 / faceted window belt',m,col)]:
        selection=(tri[...,1].min(1)<26.)&(tri[...,1].max(1)>20.)&(tri[...,2].min(1)<24.)&(tri[...,2].max(1)>11.)
        panels.append((name,render_view(tri[selection],palette[selection],view,center,axes,scale)))
    width=panels[0][1].width;h=panels[0][1].height
    out=Image.new('RGB',(3*width+12,h+28),'#18202B');draw=ImageDraw.Draw(out)
    for j,(title,img) in enumerate(panels):
        x=j*(width+6);draw.text((x+8,7),title,fill='white');out.paste(img,(x,28))
    out.save(D/'Bridge_Comparison.png')


def verify():
    b=json.loads((D/'Build.json').read_text('utf-8'))
    tb,old=load(INPUT);tf,parts=load(MODEL)
    checksum=sha256(MODEL.read_bytes()).hexdigest()
    assert checksum==b['model_sha256'] and len(parts)==b['parts']==LIMIT
    added={int(i):v for i,v in b['added'].items()};removed=set(map(int,b['removed']))
    assert parts.keys()-old.keys()==added.keys() and old.keys()-parts.keys()==removed
    assert {i for i in parts.keys()&old.keys() if signature(parts[i])!=signature(old[i])}==set(map(int,b['changed']))
    gb=groups(tb.find('ship'));gf=groups(tf.find('ship'))
    assert gb.keys()==gf.keys()
    for name,g in gb.items():
        assert ids(gf[name])==[i for i in ids(g) if i not in removed]+[i for i,r in added.items() if r['group']==name]
    decorative=[i for i,r in added.items() if r['label']!='Faceted original bridge glazing belt']
    assert all(parts[i].get('ignorePhysics')=='true' for i in decorative)
    stock=np.load(STOCK)
    children,cust,_=(custom_template() if any(p.get('isCustomPart','').lower()=='true' for p in parts.values())
                     else ([],None,None))
    actual,preview=scene(parts,stock,children)
    hydro=as_report(rows(parts,json.loads(MASS_TABLE.read_text('utf-8'))['parts'],children))
    assert cust==b['evidence']['hydro']['saved_custom_prefab_sha256']
    for key,value in hydro.items():
        assert np.allclose(value,b['evidence']['hydro']['after'][key],rtol=0,atol=1e-6),(key,value)
    band=np.array([native.mesh(parts[i])[0][:,1].min() for i in ids(gf['Waterline lower'])]);assert abs(band).max()<.001
    doors,ladders=fittings(b,parts,actual,stock)
    result=dict(sha256=checksum,parts=len(parts),added_decorative_physics_disabled=len(decorative),
                hull=hull_checks(b,old,parts),radar=arrays(b,parts,actual,stock),rails=rails(b,parts,old,stock),
                doors=doors,ladders=ladders,bridge_belt=belt_checks(b,parts,actual,stock),hydro=hydro,
                band_sections=len(band),game_load='Not checked')
    m,c=render(preview)
    bridge_comparison(m,c,stock,old)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    verify()
