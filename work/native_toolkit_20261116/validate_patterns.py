from pathlib import Path
import sys,json,math,hashlib
import xml.etree.ElementTree as ET
BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(BASE),str(BASE/'_deps'),r'C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts']
import numpy as np
import native_geometry as ng
import native_core as c
import native_patterns as p
from validate_tool import independent_meshes,contains_counts


def inside(poly,points):
    poly=np.array(poly); nxt=np.roll(poly,-1,axis=0); edges=nxt-poly
    # Ellipse vertices are clockwise in XZ; left normals point outside.
    normals=np.column_stack([-edges[:,1],edges[:,0]]); normals/=np.linalg.norm(normals,axis=1)[:,None]
    return np.all(np.einsum('pni,ni->pn',points[:,None,:]-poly[None,:,:],normals)<-1e-8,axis=1)


def main():
    rng=np.random.default_rng(1663); records=[]
    a,b=4.465501127,3.319506974; e=math.sqrt(1-(b/a)**2)
    assert abs(p.ellipse_axes(a,eccentricity=e)[1]-b)<1e-12
    for mode,tilt in [('701',25),('701',-25),('mixed',25),('mixed',-25),('0',0)]:
        m=p.make_ellipse(a,eccentricity=e,segments=30,thickness=.17,height=1,lip_height=.3,tilt=tilt,mode=mode,radius_reference='body')
        meshes=independent_meshes(m); d=m.info; volume=sum(v for _,_,v in meshes)
        assert abs(volume-d['expected_volume'])<1e-8
        target=np.array(d['base_outline']); assert np.max(abs((target[:,0]/b)**2+(target[:,1]/a)**2-1))<1e-12
        # Face-normal offsets must remain exactly inward at all corners and heights.
        for outer_key,inner_key in [('base_outline','inner_outline'),('top_outline','top_inner_outline')]:
            outer=np.array(d[outer_key]); inner=np.array(d[inner_key]); edge=np.roll(outer,-1,axis=0)-outer
            nn=np.column_stack([-edge[:,1],edge[:,0]]);nn/=np.linalg.norm(nn,axis=1)[:,None]
            assert np.max(abs(((inner-outer)*nn).sum(1)+.17))<1e-9
        errors=[]; n=d['segments']; per=len(meshes)//n
        for i in range(n):
            va=np.unique(np.round(np.concatenate([q[0] for q in meshes[i*per:(i+1)*per]]),9),axis=0)
            j=(i+1)%n; vb=np.unique(np.round(np.concatenate([q[0] for q in meshes[j*per:(j+1)*per]]),9),axis=0)
            distances=np.linalg.norm(va[:,None,:]-vb[None,:,:],axis=2).min(1)
            assert np.count_nonzero(distances<1e-7)>=4,'shared corner mismatch'
            errors.extend(distances[distances<1e-7])
        points=rng.uniform([-b-.1,.001,-a-.1],[b+.1,1.299,a+.1],(2400,3)); count=contains_counts(meshes,points)
        expected=np.zeros(len(points),dtype=bool)
        for k,pt in enumerate(points):
            fraction=max(0,(pt[1]-1)/.3)
            outer=np.array(d['base_outline'])*(1-fraction)+np.array(d['top_outline'])*fraction
            inner=np.array(d['inner_outline'])*(1-fraction)+np.array(d['top_inner_outline'])*fraction
            expected[k]=inside(outer,pt[[0,2]][None,:])[0] and not inside(inner,pt[[0,2]][None,:])[0]
        assert np.array_equal(count>0,expected),'ellipse coverage/hole mismatch'
        assert np.all(count<=1),'ellipse solid overlap'
        records.append(dict(mode=mode,tilt=tilt,parts=len(m.parts),counts=m.counts(),volume=volume,max_shared_corner_error=float(max(errors)),sampled_points=len(points)))
    # Eccentricity zero must use the existing circle contract, including inward radial thickness.
    z=p.make_ellipse(2,eccentricity=0,mode='0'); assert z.counts()['701']==0
    template_records=[]
    for ref in (1,2,3):
        path=BASE/'inputs'/f'reference_{ref}.napart'
        for method in ('fit','copy'):
            m=p.make_template_pattern(path,major=a,minor=b,segments=30,method=method,part_index=0)
            if method=='fit':
                meshes=independent_meshes(m)
                for i in range(30):
                    va=meshes[i][0]; vb=meshes[(i+1)%30][0]
                    dist=np.linalg.norm(va[:,None,:]-vb[None,:,:],axis=2).min(1)
                    assert np.count_nonzero(dist<1e-7)>=4,'template ends not welded'
            else:
                # Rigid copying must preserve every pairwise vertex distance, including mirrored scales.
                _,node=c.read_document(path); old=ng.mesh(node.findall('part')[0])[0]
                baseline=np.linalg.norm(old[:,None,:]-old[None,:,:],axis=2)
                for part in m.parts:
                    vv=ng.mesh(part.xml)[0]; delta=np.linalg.norm(vv[:,None,:]-vv[None,:,:],axis=2)
                    assert np.max(abs(delta-baseline))<1e-7
            template_records.append(dict(reference=ref,method=method,parts=len(m.parts),counts=m.counts()))
    # All template parts can be copied without discarding the mixed source hierarchy.
    allparts=p.make_template_pattern(BASE/'inputs/reference_2.napart',segments=12,method='copy',part_index=None)
    assert len(allparts.parts)==18*12 and allparts.counts()['0']==18*12
    original3=json.loads((BASE/'reference_3_analysis.json').read_text(encoding='utf-8'))
    assert hashlib.sha256(Path(original3['source']).read_bytes()).hexdigest()==original3['sha256']
    import tkinter as tk
    from native_gui import App
    root=tk.Tk();root.withdraw();app=App(root);app.ellipse_preset();root.update();assert app.valid,app.last_error
    assert app.model.counts()=={'0':0,'701':60}
    app.template_source=BASE/'inputs/reference_3.napart'; app.template_choices_list=p.template_choices(app.template_source)
    app.template_piece.configure(values=['All parts']+[pid for pid,_ in app.template_choices_list]);app.template_piece.current(1);app.book.select(4);app.generate();root.update();assert app.valid,app.last_error
    for language in [1,0]:
        before={k:v.get() for k,v in app.vars.items()};app.lang_combo.current(language);app.language_changed();root.update()
        assert app.valid and before=={k:v.get() for k,v in app.vars.items()}
    root.destroy()
    result=dict(passed=True,ellipse_cases=records,template_cases=template_records,eccentricity=e,eccentricity_zero_circle_passed=True,
                full_component_array_parts=len(allparts.parts),gui_ellipse_template_bilingual=True,reference3_unchanged=True,game_runtime_test=False)
    (BASE/'patterns_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
