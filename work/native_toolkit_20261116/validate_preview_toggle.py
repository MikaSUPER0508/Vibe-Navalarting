from pathlib import Path
import io
import json
import sys
import zipfile
from unittest.mock import patch

BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(BASE),str(BASE/'_deps')]
import tkinter as tk
import native_core as c
from native_gui import App


def main():
    root=tk.Tk(); root.withdraw(); app=App(root); root.update()
    preview=app.preview
    assert app.valid and preview.render_enabled.get()
    assert any(preview.canvas.type(x)=='image' for x in preview.canvas.find_all())
    view=(preview.yaw,preview.pitch,preview.zoom)
    preview.render_toggle.invoke(); root.update()
    assert not preview.render_enabled.get() and not preview.polygons and preview.photo is None
    assert not any(preview.canvas.type(x)=='image' for x in preview.canvas.find_all())
    assert not any(preview.section.type(x)=='polygon' for x in preview.section.find_all())
    with patch.object(c,'raster_image',wraps=c.raster_image) as raster, patch.object(preview,'_prepare_model',side_effect=AssertionError('Preview preparation ran while disabled')):
        app.vars['r_R'].set('2.3'); app.generate(); root.update(); assert app.valid,app.last_error
        preview.draw(); preview.draw_section(); preview.set_view(45,30)
        preview.start_drag(type('E',(),{'x':100,'y':100})()); preview.drag(type('E',(),{'x':120,'y':110})()); preview.wheel(type('E',(),{'delta':120})())
        app.lang_combo.current(1); app.language_changed(); root.update()
        assert not preview.render_enabled.get() and view==(preview.yaw,preview.pitch,preview.zoom)
        text=' '.join(preview.canvas.itemcget(x,'text') for x in preview.canvas.find_all())
        assert 'rendering is off' in text
        assert raster.call_count==0
        assert app.model.info['outer_radius']==2.3
        ship=c.xml_bytes(c.ship_document(app.model)); assert b'<ship' in ship
        assert raster.call_count==0
        # Export thumbnails remain a separate required output, not live preview rendering.
        archive=c.component_zip(app.model,'PreviewOff')
        assert raster.call_count==1
        with zipfile.ZipFile(io.BytesIO(archive)) as z: assert 'PreviewOff/PreviewOff.png' in z.namelist()
        app.ellipse_preset(); root.update(); assert app.valid and raster.call_count==1
        app.book.select(1); app.generate(); root.update(); assert app.valid and raster.call_count==1
        app.book.select(0); app.generate(); root.update(); assert app.valid and raster.call_count==1
        app.lang_combo.current(0); app.language_changed(); root.update(); assert raster.call_count==1
    latest=app.model; preview.render_toggle.invoke(); root.update()
    assert preview.render_enabled.get() and preview.model is latest and preview._prepared_model is latest
    assert preview.polygons and any(preview.canvas.type(x)=='image' for x in preview.canvas.find_all())
    assert any(preview.section.type(x)=='polygon' for x in preview.section.find_all())
    assert view==(preview.yaw,preview.pitch,preview.zoom)
    # Repeated toggles must keep a single observer and render only once on resume.
    assert len(preview.render_enabled.trace_info())==1
    for _ in range(5):
        with patch.object(c,'raster_image',wraps=c.raster_image) as raster:
            preview.render_toggle.invoke(); root.update()
            assert not preview.render_enabled.get() and raster.call_count==0
            preview.render_toggle.invoke(); root.update()
            assert preview.render_enabled.get() and raster.call_count==1
            assert len(preview.render_enabled.trace_info())==1
    root.destroy()
    report=dict(passed=True,version=c.VERSION,live_rendering_stopped=True,polygon_preparation_skipped=True,
                no_raster_on_parameter_language_tab_or_view_events=True,parameters_and_ship_export_work=True,
                component_thumbnail_export_works=True,reenables_latest_model=True,camera_retained=True,bilingual=True,
                repeated_toggles_no_duplicate_refresh=True)
    (BASE/'preview_toggle_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
