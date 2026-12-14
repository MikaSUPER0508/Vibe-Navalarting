from pathlib import Path
import re, sys, json, hashlib
from collections import defaultdict
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'alaska_cgn42_trim_045'))
import stern_name as st
from tune import np, load, native
from shapely.geometry import Polygon,MultiPoint
from shapely.affinity import scale,translate
from shapely.ops import unary_union
from shapely import union_all
from audit_na import load_bytes
from PIL import Image,ImageDraw

SOURCE=D/'input.na'
TARGET=D/'USS CGN-42 Alaska.na'
FACT=1.10
fg='E2E2E2'; bg='000000'

def paint_shape(p):
    return MultiPoint(native.mesh(p)[0][:,:2]).convex_hull

def read_reference(p):
    refs=json.loads((D.parent/'alaska_cgn42_skin/Build.json').read_text('utf-8'))['details']['digits']
    offsets=[]
    for black,white in zip(refs[::2],refs[1::2]):
        samples=[]
        for row in [black,white]:
            assert all(p[i].find('color').get('hex')==row['color'] for i in row['parts'])
            pts=np.concatenate([native.mesh(p[i])[0] for i in row['parts']]);screen=pts[:,[2,1]]*[-row['side'],1];samples.append(screen)
        shadow,letter=samples
        # Extreme right and lower points belong to the exposed drop shadow,
        # even after the original hidden overlaps have been clipped away.
        offsets.append([(shadow[:,0].max()-letter[:,0].max())/np.ptp(letter[:,1]),
                        (shadow[:,1].min()-letter[:,1].min())/np.ptp(letter[:,1])])
    assert np.all(np.array(offsets)[:,0]>0) and np.all(np.array(offsets)[:,1]<0)
    return np.median(offsets,axis=0),offsets

def cells(poly):
    for quad in st.quad_areas(poly.simplify(1e-8,preserve_topology=True)):
        tri=Polygon(quad).convex_hull.simplify(1e-9)
        if tri.area<1e-10:continue
        if len(tri.exterior.coords)!=4:
            yield quad
        else:
            vertices=np.asarray(tri.exterior.coords)[:3];mids=(vertices+np.roll(vertices,-1,axis=0))/2
            for i in range(3):
                yield np.array([vertices[i],mids[i],vertices.mean(0),mids[i-1]])

def preview(parts,tiles,area):
    low=np.array(area.bounds[:2]);high=np.array(area.bounds[2:]);mid=(low+high)*.5
    width,height=1500,420; factor=width/(high[0]-low[0]+.45)
    img=Image.new('RGB',(width,height),'#707472');pen=ImageDraw.Draw(img)
    for col in (bg,fg):
        for i in tiles[col]:
            t=native.mesh(parts[i])[0]; outline=MultiPoint(t[:,:2]).convex_hull
            xy=(np.asarray(outline.exterior.coords)-mid)*[factor,-factor]+[width/2,height/2]
            pen.polygon([tuple(q) for q in xy],fill='#'+col)
    img.resize((900,252),Image.Resampling.LANCZOS).save(D/'ALASKA.png')

def build():
    raw=SOURCE.read_bytes(); s=load(SOURCE)[1]; p={int(e.get('instanceId')):e for e in s.findall('part')}
    manifest=json.loads((D.parent/'alaska_cgn42_trim_045/stern_name_report.json').read_text('utf-8'))
    old_ids=manifest['ids']; old_set=set(old_ids); by_letter=manifest['by_letter']
    assert all(p[i].get('ignorePhysics')=='true' and p[i].find('color').get('hex')==fg for i in old_ids)
    # The game's save discarded the dedicated group. Keep all other saved metadata exactly as found.
    assert not any(old_set.intersection(map(int,g.get('ids').split(','))) for g in s.iter('group'))
    stock=st.shapes()
    for ref,ids in zip(stock,by_letter,strict=True):
        actual=unary_union([paint_shape(p[i]) for i in ids]);assert actual.symmetric_difference(ref).area<1e-5
    footprint=unary_union(stock);center=(np.array(footprint.bounds[:2])+footprint.bounds[2:])*.5
    white=[scale(poly,FACT,FACT,origin=tuple(center)) for poly in stock]; w=unary_union(white)
    ratios,sides=read_reference(p); shift=ratios*(w.bounds[3]-w.bounds[1]);
    black=[translate(poly,xoff=shift[0],yoff=shift[1]).difference(w) for poly in white]
    outline=unary_union([w,*black]); support=st.support_planes(st.shell_geometry({20:p[20]}),outline.bounds)
    assert outline.difference(unary_union([region for _,region,_ in support])).area<1e-7
    pieces={}; tiles={fg:[],bg:[]}; per_letter=defaultdict(list); next_id=max(p)+1
    for col,letters in ((fg,white),(bg,black)):
        for index,letter in enumerate(letters):
            count=0
            for plane,region,backing in support:
                for poly in st.polygons(letter.intersection(region)):
                    for xy in cells(poly):
                        # Clipping nearly collinear stock outlines can leave a
                        # sliver thinner than the game's coordinate precision.
                        if Polygon(xy).area < 5e-8:
                            continue
                        if col==fg and count<len(by_letter[index]):i=by_letter[index][count]
                        else:i=next_id;next_id+=1
                        e=st.part_from_patch(i,xy,plane);e.find('color').set('hex',col)
                        tiles[col].append(i);per_letter[(col,index)].append(i);pieces[i]=e;count+=1
    # Edit just the original letter elements. Retain even the byte formatting of all other records.
    pattern=re.compile(rb'<part\b[^>]*\binstanceId="(\d+)"[^>]*>.*?</part>',re.S)
    def xml(e):
        ET.indent(e,space='  ',level=2);return ET.tostring(e,encoding='utf-8')
    def replace(m):
        i=int(m[1]);return (xml(pieces[i]) if i in pieces else b'') if i in old_set else m[0]
    data=pattern.sub(replace,raw); extras=[e for i,e in pieces.items() if i not in old_set]
    at=data.rfind(b'</part>')+len(b'</part>');data=data[:at]+b''.join(b'\n    '+xml(e) for e in extras)+data[at:];TARGET.write_bytes(data)
    model=load_bytes(data,str(TARGET));assert model.report['passed']; final=model.parts
    assert set(final)==set(p)-old_set|set(pieces)
    assert all(ET.tostring(p[i])==ET.tostring(final[i]) for i in set(p)-old_set)
    assert ET.tostring(s.find('partGroups'))==ET.tostring(model.ship.find('partGroups'))
    shell=np.concatenate([q for _,_,q in st.shell_geometry(final)]); errs=[]; total_area_error=0; minvol=float('inf'); seen=0
    for i,e in final.items():
        if e.get('id')!='701':continue
        v,f=native.mesh(e);face=v[f[:2]];n=np.cross(face[:,1]-face[:,0],face[:,2]-face[:,0]);assert v[:4,2].mean()>v[4:,2].mean() and n[:,2].sum()>0,(i,n);seen+=1
        if i not in pieces:continue
        vvol=native.volume(v,f);assert e.get('ignorePhysics')=='true' and vvol>0;minvol=min(minvol,vvol)
        for q,expected in [(q,z) for points,z in [(v[:4],.002),(v[4:],-.001),(v[f[2:4]].mean(axis=1),-.001)] for q in points]:
            hits=native.ray_hits([q[0],q[1],-140],[0.,0.,1.],shell);assert len(hits);errs.append(abs(q[2]-(hits[0]-140)-expected))
    for col,letters in [(fg,white),(bg,black)]:
        for j,letter in enumerate(letters):
            # Round-off at shared XML vertices is below this 0.1-micron grid.
            produced=union_all([paint_shape(final[i]) for i in per_letter[col,j]],grid_size=1e-7)
            total_area_error+=produced.symmetric_difference(letter).area
    assert total_area_error<1e-5 and max(errs)<.001,(total_area_error,max(errs)); assert w.intersection(unary_union(black)).area<1e-9
    preview(final,tiles,outline)
    info=dict(input_sha256=hashlib.sha256(raw).hexdigest(),sha256=hashlib.sha256(data).hexdigest(),parts=len(final),
              original_parts=len(p),existing_white=len(old_set),white=len(tiles[fg]),shadow=len(tiles[bg]),height_m=w.bounds[3]-w.bounds[1],
              width_m=w.bounds[2]-w.bounds[0],font_scale=FACT,offset_xy_m=shift.tolist(),reference_ratios=np.asarray(sides).tolist(),
              color_shadow=bg,color_face=fg,checked_701=seen,min_letter_tile_volume_m3=minvol,max_surface_fit_error_mm=max(errs)*1000,
              outline_sum_error_m2=total_area_error,game_runtime_test=False)
    (D/'Verification.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8');print(info)

if __name__=='__main__':build()

