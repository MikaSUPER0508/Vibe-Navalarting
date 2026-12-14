from pathlib import Path
import json
import sys

BASE=Path(__file__).resolve().parent
if not getattr(sys,'frozen',False): sys.path.insert(0,str(BASE/'_deps'))


def smoke(out,ui=False):
    import native_core as c
    target=Path(out).resolve(); target.mkdir(parents=True,exist_ok=True)
    model=c.make_ring(); root=c.custom_document(model)
    (target/'smoke.napart').write_bytes(c.xml_bytes(root))
    (target/'smoke.zip').write_bytes(c.component_zip(model,'smoke'))
    top=c.raster_image(model,256,256,pitch=90)
    assert top.getpixel((128,128))[3]==0,'The center opening must remain visible in top view'
    report=dict(passed=True,version=c.VERSION,parts=len(model.parts),counts=model.counts(),bounds=model.bounds(),gui=False,renderer='per-pixel depth buffer',top_opening_visible=True)
    import native_patterns as patterns
    ellipse=patterns.make_ellipse(3,eccentricity=.6,segments=24,tilt=20,mode='701')
    assert abs(ellipse.info['minor']-2.4)<1e-12
    swept=patterns.make_template_pattern(target/'smoke.napart',major=3,minor=2.4,segments=24,part_index=0)
    assert len(swept.parts)==24
    (target/'ellipse.na').write_bytes(c.xml_bytes(c.ship_document(ellipse)))
    report.update(ellipse_eccentricity=True,template_closed_sweep=True,ellipse_parts=len(ellipse.parts))
    if ui:
        import tkinter as tk
        from native_gui import App
        window=tk.Tk(); window.withdraw(); app=App(window); window.update()
        assert app.valid,app.last_error
        values={k:v.get() for k,v in app.vars.items()}; yaw=app.preview.yaw
        app.lang_combo.current(1); app.language_changed(); window.update()
        assert values=={k:v.get() for k,v in app.vars.items()}
        assert app.preview.yaw==yaw and app.tr.lang=='en'
        app.show_help(); window.update(); assert 'Instructions' in app.help_text.get('1.0','end')
        app.lang_combo.current(0); app.language_changed(); window.update(); assert '使用说明' in app.help_text.get('1.0','end')
        assert any(app.preview.canvas.type(item)=='image' for item in app.preview.canvas.find_all())
        report.update(gui=True,bilingual=True,parameters_preserved=True,preview_polygons=len(app.preview.polygons),rendered_canvas_image=True); window.destroy()
    (target/'smoke_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    try:
        if '--smoke-test' in sys.argv:
            smoke(sys.argv[sys.argv.index('--smoke-test')+1],ui='--ui' in sys.argv)
        else:
            from native_gui import run
            run()
    except Exception as error:
        if '--smoke-test' in sys.argv:
            folder=Path(sys.argv[sys.argv.index('--smoke-test')+1]); folder.mkdir(parents=True,exist_ok=True)
            (folder/'smoke_report.json').write_text(json.dumps(dict(passed=False,error=repr(error)),ensure_ascii=False,indent=2),encoding='utf-8')
        else:
            from tkinter import messagebox
            messagebox.showerror('Native Structure Tool',str(error))
        raise
