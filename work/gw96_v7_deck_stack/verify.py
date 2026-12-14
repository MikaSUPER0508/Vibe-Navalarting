import json
import sys

from bow import START, LOW, evaluated_meshes, intersections, rails
from build import D, MODEL, sha, ET, native, np, read, color
from deck import WOOD, cap_triangles, sections, bary
from scipy.spatial import cKDTree

sys.path.append(str(D.parent/'gw96_hull'))
from preview import raster
from PIL import Image, ImageDraw, ImageFont


def tri_701(g, indices):
    return np.array([g[i] for i in indices])[:,native.F].reshape(-1,3,3)


def split_normals(t):
    norm = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); size = np.linalg.norm(norm,axis=1)
    return norm,size


def seam_rail(tris, old_rail, y):
    planes = tris[abs(tris[:,:,1]-y).max(1)<.00001]
    zs = np.linspace(START+.0001,old_rail[-1,2]-.0001,250)
    x = np.array([sections(planes,z)[:,0].max() for z in zs])
    d = x-np.interp(zs,old_rail[:,2],old_rail[:,0])
    return abs(d).max()


def paired_nodes(a,b):
    left = np.concatenate(a)
    right = np.concatenate(b)
    return float(cKDTree(right).query(left)[0].max())


def verify():
    build = json.loads((D/'Build.json').read_text(encoding='utf8'))
    assert sha(MODEL)==build['candidate_sha256']
    root, parts, geom = read(MODEL)
    old_root,old,og = read(D/'input.na')
    assert sha(D/'input.na')==build['input_sha256']
    assert len(parts)==len(root.findall('./ship/part'))==build['parts']
    assert set(old)-set(parts)==set(build['removed'])
    assert set(parts)-set(old)==set(build['added'])
    for i in set(old)&set(parts)-set(build['replaced']):
        assert ET.tostring(old[i])==ET.tostring(parts[i]),i
    groups = root.findall('./ship/partGroups/group')
    assert [(g.get('name'),g.get('hotkey')) for g in groups]==[
        (g.get('name'),g.get('hotkey')) for g in old_root.findall('./ship/partGroups/group')]
    group_members = set()
    for group,prev in zip(groups,old_root.findall('./ship/partGroups/group')):
        members = set(map(int,group.get('ids').split(',')))
        assert int(group.get('primary')) in members and members<=set(parts)
        assert members&set(old)==set(map(int,prev.get('ids').split(',')))-set(build['removed'])
        group_members.update(members)
    assert group_members==set(parts)
    assert all(parts[i].get('ignorePhysics')=='true' for i in geom if color(parts[i])==WOOD or i in build['rim'])
    world = np.array(list(geom.values()))
    assert np.isfinite(world).all()
    separation = world[:,:4,2].mean(1)-world[:,4:,2].mean(1)
    assert np.all(separation>0)
    fwd = np.cross(world[:,native.F[:2,1]]-world[:,native.F[:2,0]],world[:,native.F[:2,2]]-world[:,native.F[:2,0]])
    assert np.all(fwd[:,:,2].sum(1)>0)
    assert all(native.volume(v,native.F)>0 for v in world)

    decks = build['main_deck']
    trim = build['rim']
    stacks = sum(build['midbody_stacks'],[])
    bulk = set(geom)-set(decks+trim)-{i for i in geom if color(parts[i])==WOOD}
    mesh = evaluated_meshes(D/'final.mesh',parts)
    assert mesh.keys()==set(build['bow_instances'])
    vt,ft,kt = mesh[build['bow_instances'][0]]
    vb,fb,kb = mesh[build['bow_instances'][1]]
    t_upper,t_lower = vt[ft],vb[fb]
    assert np.isfinite(vt).all() and np.isfinite(vb).all()
    # Measure the actual outer edge of both complete horizontal interfaces
    # against the 701 belt at the exact elevations saved in V6.
    belt = [i for i in geom if color(parts[i])=='101112']
    belt_points = np.concatenate([geom[i] for i in belt])
    upper_error = seam_rail(t_upper,rails(belt_points,LOW),LOW)
    lower_error = seam_rail(t_lower,rails(belt_points,0.),0.)
    result = dict(belt_max_gap_m={'top':upper_error,'bottom':lower_error})
    assert max(upper_error,lower_error)<.001,result

    aft = tri_701(geom,[i for i in bulk if geom[i][:,2].min()<START-1e-5 and geom[i][:,2].max()>START-.01])
    aft_errors = {}
    for name,t,y0,y1 in [('upper',t_upper,.751,8.414),('lower',t_lower,-6.803,-.001)]:
        p = np.linspace(y0,y1,225)
        current = intersections(t,np.c_[p,np.full_like(p,START+.000045)],(1,2),0)
        reference = intersections(aft,np.c_[p,np.full_like(p,START-.000045)],(1,2),0)
        assert np.isfinite(current).all() and np.isfinite(reference).all()
        aft_errors[name] = float(abs(current-reference).max())
    assert max(aft_errors.values())<.001,aft_errors
    result['bow_aft_former_max_gap_m']=aft_errors

    # Check final faces of the walkable surface against the model readback.
    support = np.r_[cap_triangles(tri_701(geom,stacks)),cap_triangles(t_upper,.85)]
    support = support[support[:,:,1].min(1)>7.75]
    b = bary(32)
    pts = (b @ tri_701(geom,decks).reshape(-1,12,3,3)[:,8:10]).reshape(-1,3)
    floor = (b @ tri_701(geom,decks).reshape(-1,12,3,3)[:,10:12]).reshape(-1,3)
    y1 = intersections(support,pts[:,[0,2]],(0,2),1)
    y0 = intersections(support,floor[:,[0,2]],(0,2),1)
    assert np.isfinite(y1).all() and np.isfinite(y0).all()
    assert (pts[:,1]-y1).min()>0, (pts[:,1]-y1).min()
    assert (y0-floor[:,1]).min()>-.001, (y0-floor[:,1]).min()
    result['main_deck'] = dict(top_relief_m=[float((pts[:,1]-y1).min()),float((pts[:,1]-y1).max())],
                              minimum_contact_depth_m=float((y0-floor[:,1]).min()), sampled_points=len(pts),
                              thickness_range_m=build['main_deck_thickness_m'],
                              tip_setback_m=float(vt[:,2].max()-pts[:,2].max()))

    qd = build['quarterdeck']
    supported = [i for i in bulk if geom[i][:,2].min()<-67.54 and geom[i][:,2].max()>-73.71]
    sky = cap_triangles(tri_701(geom,supported),.75)
    low = sky[(sky[:,:,1].min(1)>=4.94)&(sky[:,:,1].max(1)<5.90)]
    t = tri_701(geom,qd).reshape(-1,12,3,3)
    q_top = (b @ t[:,8:10]).reshape(-1,3)
    q_bottom = (b @ t[:,10:12]).reshape(-1,3)
    rise = intersections(low,q_top[:,[0,2]],(0,2),1)
    sight = intersections(sky,q_top[:,[0,2]],(0,2),1)
    exposed = np.isfinite(rise)&(sight<=rise+.40)
    assert (q_top[exposed,1]-rise[exposed]).min()>-.001
    near = intersections(low,q_bottom[:,[0,2]],(0,2),1)
    sight = intersections(sky,q_bottom[:,[0,2]],(0,2),1)
    relevant = np.isfinite(near)&(sight<=near+.40)
    assert (near[relevant]-q_bottom[relevant,1]).min()>-.001
    result['quarterdeck'] = dict(repaired_parts=qd, lowest_node_before_m=float(np.concatenate([og[i] for i in qd])[:,1].min()),
                                 lowest_node_after_m=float(np.concatenate([geom[i] for i in qd])[:,1].min()),
                                 visible_support_samples=int(exposed.sum()))

    max_seam = paired_nodes([geom[i][:4] for i in range(2847,2851)], [geom[i][4:] for i in decks[:4]])
    max_seam = max(max_seam, paired_nodes([geom[i][:4] for i in range(2867,2871)], [geom[i][4:] for i in qd]))
    p2p = np.concatenate([geom[i] for i in decks+trim+stacks])
    pairs = cKDTree(p2p).query_pairs(.00025,output_type='ndarray')
    if len(pairs):
        max_seam = max(max_seam,float(np.linalg.norm(p2p[pairs[:,0]]-p2p[pairs[:,1]],axis=1).max()))
    for i,j in zip(trim,trim[1:]):
        if abs(geom[i][:4,2].mean()-geom[j][4:,2].mean())<.0002:
            max_seam = max(max_seam,paired_nodes([geom[i][:4]],[geom[j][4:]]))
    assert max_seam<.001,max_seam
    result['shared_701_corners_max_m']=max_seam

    for name,ids,v,f in [('upper',build['topsides_removed'],vt,ft),('lower',build['underwater_removed'],vb,fb)]:
        before=sum(native.volume(og[i],native.F) for i in ids)
        after=native.volume(v,f)
        print(name,'solid volumes',before,after)
        assert after>0 and abs(after/before-1)<.02
        result[f'{name}_bow_volume_m3']=[before,after]
    result.update(input_parts=len(old),output_parts=len(parts),abcd_forward_count=len(geom),
                  game_spline_evaluator_verified=True, game_editor_loaded=False,
                  candidate_sha256=sha(MODEL), input_sha256=sha(D/'input.na'), sample_sha256=sha(D/'demo.na'))
    return result, (old,og,{}), (parts,geom,mesh)


def preview(before,after):
    def triangles(scene):
        parts,g,mesh = scene
        t = list(tri_701(g,g.keys()))
        palette = [[int(color(parts[i])[k:k+2],16) for k in (0,2,4)] for i in g for _ in range(12)]
        for i,(v,f,_) in mesh.items():
            t.extend(v[f]); palette.extend([[int(color(parts[i])[k:k+2],16) for k in (0,2,4)]]*len(f))
        return np.array(t),np.array(palette)

    source = [triangles(scene) for scene in [before,after]]
    views = [
        ('Bow quarter', [.9,.44,.42], [0,4.5,93], [21,8.2], 24),
        ('Underwater bow', [1,-.04,.14], [0,-3.4,92], [19,4.9], 26),
        ('Main deck and metal rim', [1,.76,.82], [0,8,0], [20,8.8], 25),
        ('Aft deck transition', [1,.75,-.32], [0,6,-75], [15,7.6], 33),
    ]
    base = Image.new('RGB',(2040,1730),(24,32,43))
    draw = ImageDraw.Draw(base)
    bold=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',32)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',23)
    draw.text((15,13),'GW96  /  Deck stack and spline bow',font=bold,fill='#f4f6f9')
    y=62
    for name,eye,center,half,px in views:
        for j,(triangles,palette) in enumerate(source):
            x = 12+j*1016
            draw.text((x,y),f'V{6+j}  /  {name}',font=font,fill='#cfdbe8')
            image,_ = raster(triangles,palette,eye,center,half,px)
            if image.height>448:
                image=image.crop((0,0,image.width,448))
            base.paste(image,(x,y+27))
        y+=image.height+33
    base.crop((0,0,2040,min(y,base.height))).save(D/'Comparison.png')


if __name__=='__main__':
    result,before,after=verify()
    print(json.dumps(result,indent=2),flush=True)
    (D/'Verification.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    preview(before,after)
