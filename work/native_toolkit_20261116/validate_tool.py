"""Independent actual-native-mesh, topology, IO and bilingual UI validation."""
from pathlib import Path
import copy
import hashlib
import io
import json
import math
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE/'_deps'))
sys.path.insert(0,r'C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts')
import numpy as np
import native_geometry as ng
from inspect_custom_part import inspect_custom
import native_core as c


def planes(v,f):
    tri=v[f]; nn=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); ll=np.linalg.norm(nn,axis=1); good=ll>1e-12
    nn=nn[good]/ll[good,None]; dd=(tri[good,0]*nn).sum(1)
    allp=np.column_stack([nn,dd]); _,index=np.unique(np.round(allp,8),axis=0,return_index=True)
    return allp[index]


def independent_meshes(model):
    result=[]
    for part in model.parts:
        v,f=ng.mesh(part.xml); v0,f0=c.native_mesh(part.xml)
        assert np.max(abs(v-np.array(v0)))<3e-10,'decoder mismatch'
        assert np.array_equal(f,np.array(f0)),'triangle mismatch'
        vol=ng.volume(v,f); assert vol>1e-14,(part.region,vol)
        assert ng.convex_error(v,f)<1e-7,'nonconvex/folded actual native faces'
        result.append((v,f,vol))
    return result


def contains_counts(meshes,points):
    count=np.zeros(len(points),dtype=int)
    for v,f,_ in meshes:
        mask=np.all(points>v.min(0)-1e-8,axis=1)&np.all(points<v.max(0)+1e-8,axis=1)
        p=planes(v,f)
        ids=np.nonzero(mask)[0]
        if len(ids): count[ids]+=np.all(points[ids]@p[:,:3].T-p[:,3]<1e-8,axis=1)
    return count


def ring_checks():
    rng=np.random.default_rng(4616); records=[]
    for segments,tilt,lip_height in [(6,33,.3),(24,-35,.4),(36,25,.3),(36,math.degrees(math.atan(.1/.3)),.3),(24,0,.3),(24,25,0)]:
        for mode in ['mixed','0','701']:
            center=(1.23,-.8,2.34); angle=13
            model=c.make_ring(2,.1,1,segments,lip_height,tilt,mode,'maximum',center,angle)
            meshes=independent_meshes(model); d=model.info; n=d['segments']; rb,rt=d['body_outer_radius'],d['top_outer_radius']
            expected=n*math.sin(2*math.pi/n)*((rb*.1-.1**2/2)*1+(((rb+rt)/2)*.1-.1**2/2)*lip_height)
            volume=sum(v for _,_,v in meshes); assert abs(volume-expected)<1e-8*max(1,expected),(mode,volume,expected)
            points=rng.uniform([-2.3,-.06,-2.3],[2.3,1+lip_height+.06,2.3],size=(1100,3))
            # Add samples near both radii and through the empty center, not just outside the ring.
            theta=rng.uniform(0,2*math.pi,800); yy=rng.uniform(.001,1+lip_height-.001,800)
            outer=np.where(yy<=1,rb,rb+(rt-rb)*(yy-1)/max(lip_height,1e-10))
            radii=outer-rng.uniform(-.05,.16,800)
            points=np.concatenate([points,np.column_stack([radii*np.sin(theta),yy,radii*np.cos(theta)])])
            theta=np.arctan2(points[:,0],points[:,2])-math.radians(angle)
            diff=(theta%(2*math.pi/n))-math.pi/n
            outer=np.where(points[:,1]<=1,rb,rb+(rt-rb)*(points[:,1]-1)/max(lip_height,1e-10))
            radial=np.hypot(points[:,0],points[:,2]); ro=outer*math.cos(math.pi/n)/np.cos(diff); ri=(outer-.1)*math.cos(math.pi/n)/np.cos(diff)
            target=(points[:,1]>0)&(points[:,1]<1+lip_height)&(radial>ri)&(radial<ro)
            # Exclude exact geometric boundaries, where both adjacent closed solids may own the point.
            safe=(np.abs(radial-ri)>1e-6)&(np.abs(radial-ro)>1e-6)&(np.abs(points[:,1]-1)>1e-6)
            points+=np.array(center); count=contains_counts(meshes,points)
            assert np.array_equal(count[safe]>0,target[safe]),f'opening/surface coverage mismatch {segments} {tilt} {mode}'
            assert np.all(count[safe]<=1),'overlapping solids'
            # Shared angular boundaries are checked on the actual serialized native vertices.
            per_sector=len(model.parts)//n; seam_error=0
            for i in range(n):
                boundary=math.radians(angle)+(i+1)*2*math.pi/n; radial_axis=np.array([math.sin(boundary),0,math.cos(boundary)]); tangent=np.array([math.cos(boundary),0,-math.sin(boundary)])
                boundary_sets=[]
                for sector in [i,(i+1)%n]:
                    v=np.concatenate([m[0] for m in meshes[sector*per_sector:(sector+1)*per_sector]])
                    v=v-np.array(center); good=(abs(v@tangent)<1e-7)&(v@radial_axis>0)
                    boundary_sets.append(np.unique(np.round(v[good],9),axis=0))
                a,b=boundary_sets; assert len(a) and len(b)
                # Different part types may subdivide the same flat boundary into different collinear points.
                for source,dest in [(a,b),(b,a)]:
                    # The shared boundary's outer/inner extrema at each stage must match.
                    for y in [0,1,1+lip_height]:
                        s=source[np.abs(source[:,1]-y)<1e-7]; t=dest[np.abs(dest[:,1]-y)<1e-7]
                        if not len(s) or not len(t): continue
                        for fn in (np.min,np.max): seam_error=max(seam_error,abs(float(fn(s@radial_axis)-fn(t@radial_axis))))
            assert seam_error<1e-7,seam_error
            with tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/'test.napart'; path.write_bytes(c.xml_bytes(c.custom_document(model)))
                audit=inspect_custom(path,tolerance=1e-7); assert audit['passed'],audit
            records.append(dict(segments=n,tilt=tilt,lip_height=lip_height,mode=mode,parts=len(model.parts),counts=model.counts(),volume=volume,expected_volume=expected,max_seam_error=seam_error,sampled_points=len(points),metadata_passed=True))
    return records


def rod_checks():
    rng=np.random.default_rng(1300); vectors=[[-3,4,0],[3,4,0],[0,4,0],[0,-4,0],[0,0,-5],[-3,4,-5]]+rng.normal(size=(18,3)).tolist()
    errors=[]
    for mode in ['0','701']:
        for v in vectors:
            a=np.array([2.1,-3,4.4]); b=a+v; model=c.make_rods([a,b],.03,mode); meshes=independent_meshes(model)
            # The actual vertex end planes must be centered exactly on the requested points.
            axis=(b-a)/np.linalg.norm(b-a); vv=np.concatenate([v for v,_,_ in meshes]); axial=(vv-a)@axis
            assert abs(axial.min())<1e-8 and abs(axial.max()-np.linalg.norm(b-a))<1e-8
            for target in [a,b]:
                p=vv[abs((vv-target)@axis)<1e-8]
                # Center in the plane comes from the symmetric radial min/max, not duplicate weighting.
                u=np.array(c.unit(c.cross((0,1,0) if abs(axis[1])<.9 else (1,0,0),axis))); w=np.cross(axis,u)
                err=max(abs(((p-target)@u).min()+((p-target)@u).max()),abs(((p-target)@w).min()+((p-target)@w).max()))/2
                errors.append(err); assert err<1e-8
    return dict(directions=len(vectors),modes=2,max_endpoint_center_error=max(errors))


def perimeter_checks():
    rng=np.random.default_rng(1611); volumes=[]
    for mode in ['0','701']:
        model=c.make_perimeter(4,2,3,.1,1,mode); meshes=independent_meshes(model); volumes.append(sum(m[2] for m in meshes))
        pts=np.column_stack([rng.uniform(-.8,.8,100),rng.uniform(.01,.99,100),rng.uniform(-1.7,1.7,100)])
        # Keep only points safely inside the trapezoid's empty interior.
        assert not np.any(contains_counts(meshes,pts))
    assert abs(volumes[0]-volumes[1])<1e-8
    return dict(volumes=volumes,opening_samples=200)


def io_checks():
    model=c.make_ring(2,.1,1,12,.2,25)
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp); root=c.ship_document(c.make_rods([(0,0,0),(0,2,0)])); ship=root.find('ship')
        original=ship.find('part'); original.set('instanceId','42'); original.set('mirroredPartId','81'); original.set('customPartId','retained'); original.find('scale').set('x','-1')
        original.find('color').set('deckType','Wooden'); ET.SubElement(original,'unknown',flag='keep')
        pg=ship.find('partGroups'); pg.clear()
        for k in range(10): ET.SubElement(pg,'group',name=f'g{k}',hotkey=str(k),primary='42',ids='42')
        ET.SubElement(ship,'unknownShipField',value='keep'); ET.SubElement(root,'unknownRootField',value='keep')
        unknown=copy.deepcopy(original); unknown.set('id','9999'); unknown.set('instanceId','81'); unknown.set('modname','example.namod'); ship.insert(1,unknown)
        src=temp/'source.na'; src.write_bytes(c.xml_bytes(root)); before=src.read_bytes(); baseline=ET.fromstring(before)
        result,report=c.append_document(src,model)
        assert src.read_bytes()==before
        for a,b in zip(baseline.find('ship').findall('part'),result.find('ship').findall('part')): assert ET.tostring(a)==ET.tostring(b)
        assert ET.tostring(baseline.find('./ship/partGroups'))==ET.tostring(result.find('./ship/partGroups'))
        assert ET.tostring(baseline.find('./ship/unknownShipField'))==ET.tostring(result.find('./ship/unknownShipField'))
        assert ET.tostring(baseline.find('unknownRootField'))==ET.tostring(result.find('unknownRootField'))
        ids=[p.get('instanceId') for p in result.findall('./ship/part')]; assert len(ids)==len(set(ids)); assert not report['new_group']
        # The same reader must accept the user's reference with a mirrored native-0 scale.
        for path in [BASE/'inputs/reference_1.napart',BASE/'inputs/reference_2.napart']:
            old,node=c.read_document(path); factor=1.37; pivot=(3,-2,1); scaled,model2=c.scale_document(path,factor,pivot)
            for a,b in zip(node.findall('part'),scaled.find('customPart').findall('part')):
                va,_=ng.mesh(a); vb,_=ng.mesh(b); assert np.max(abs(vb-(np.array(pivot)+(va-np.array(pivot))*factor)))<1e-8
                for tag in ['rotation','scale','color','armor']:
                    assert ET.tostring(a.find(tag))==ET.tostring(b.find(tag))
            out=temp/'scaled.napart'; out.write_bytes(c.xml_bytes(scaled)); assert inspect_custom(out,tolerance=1e-7)['passed']
        archive=c.component_zip(model,'结构测试')
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            assert set(z.namelist())=={'结构测试/结构测试.napart','结构测试/结构测试.png'}
            from PIL import Image
            image=Image.open(io.BytesIO(z.read('结构测试/结构测试.png'))); assert image.size==(512,512) and image.mode=='RGBA'; assert image.getextrema()[3][0]==0
    # Numeric entry must reject calls/attributes, not execute them.
    assert abs(c.number('2*sin(30)')-1)<1e-12
    for text in ["__import__('os')",'a.b','[1,2]','nan','1/0']:
        try: c.number(text)
        except ValueError: pass
        else: raise AssertionError('Unsafe numeric parser accepted '+text)
    return dict(old_parts_groups_unknown_fields_preserved=True,unique_ids=True,source_unchanged=True,mirrored_reference_scaling=True,component_zip_thumbnail=True,safe_numeric_inputs=True)


def gui_smoke():
    import tkinter as tk
    from native_gui import App
    root=tk.Tk(); root.withdraw(); app=App(root); root.update()
    assert app.valid and app.model.counts()=={'0':36,'701':36},app.last_error
    points=app.vars['r_R'].get(); polygons=len(app.preview.polygons); assert polygons>50
    app.lang_combo.current(1); app.language_changed(); root.update()
    assert app.vars['r_R'].get()==points and app.tr.lang=='en' and len(app.preview.polygons)==polygons
    assert 'Native Structure' in root.title()
    for widget,key in app.text_widgets: assert not any('\u3400'<=ch<='\u9fff' for ch in str(widget.cget('text'))),(key,widget.cget('text'))
    app.show_help(); root.update(); assert 'Instructions' in app.help_text.get('1.0','end')
    app.lang_combo.current(0); app.language_changed(); root.update(); assert '使用说明' in app.help_text.get('1.0','end')
    app.help_window.destroy(); app.reference_preset(); app.mode_combo.current(1); app.generate(); root.update()
    assert app.valid and app.model.counts()['701']==0,app.last_error
    assert len(app.model.parts)==108,('reference-like 2-wedge sectors',len(app.model.parts))
    for tab in [1,2]: app.book.select(tab); app.generate(); root.update(); assert app.valid,app.last_error
    root.destroy()
    return dict(automatic_preview=True,both_languages=True,help_both_languages=True,values_preserved=True,reference_preset_108_parts=True,rod_and_wall_tabs=True)


def main():
    checks={}
    for name,fn in [('rings',ring_checks),('rods',rod_checks),('perimeter',perimeter_checks),('io',io_checks),('gui',gui_smoke)]:
        print('checking',name,flush=True); checks[name]=fn(); print('PASS',name,flush=True)
    checks['reference_originals_unchanged']=[]
    for report in json.loads((BASE/'reference_analysis.json').read_text(encoding='utf-8')):
        digest=hashlib.sha256(Path(report['source']).read_bytes()).hexdigest(); assert digest==report['sha256']; checks['reference_originals_unchanged'].append(digest)
    result=dict(passed=True,checks=checks,game_runtime_test=False)
    (BASE/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps({k:v for k,v in checks.items() if k!='rings'},ensure_ascii=False,indent=2))


if __name__=='__main__': main()
