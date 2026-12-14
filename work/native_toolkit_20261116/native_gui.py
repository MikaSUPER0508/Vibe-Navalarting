from __future__ import annotations
import copy
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
import xml.etree.ElementTree as ET
import native_core as c
import native_patterns as patterns
from i18n import Translator


class Preview(ttk.Frame):
    def __init__(self,parent,tr):
        super().__init__(parent)
        self.tr=tr; self.text_widgets=[]
        self.model=None; self.polygons=[]; self.yaw=-35; self.pitch=26; self.zoom=1; self.last=None
        self.render_enabled=tk.BooleanVar(value=True); self._prepared_model=None; self.photo=None; self.view_controls=[]
        bar=ttk.Frame(self); bar.pack(fill='x',padx=12,pady=(10,5))
        heading=ttk.Label(bar,text=tr('preview'),style='Heading.TLabel'); heading.pack(side='left'); self.text_widgets.append((heading,'preview'))
        self.render_toggle=ttk.Checkbutton(bar,text=tr('render_preview'),variable=self.render_enabled)
        self.render_toggle.pack(side='left',padx=12); self.text_widgets.append((self.render_toggle,'render_preview'))
        for label,ya,pa in [('three_d',-35,26),('top',0,90),('front',0,0)]:
            button=ttk.Button(bar,text=tr(label),width=6,command=lambda y=ya,p=pa:self.set_view(y,p)); button.pack(side='right',padx=3); self.text_widgets.append((button,label))
            self.view_controls.append(button)
        self.edges=tk.BooleanVar(value=True)
        edges=ttk.Checkbutton(bar,text=tr('edges'),variable=self.edges,command=self.draw); edges.pack(side='right',padx=8); self.text_widgets.append((edges,'edges'))
        self.view_controls.append(edges)
        self.canvas=tk.Canvas(self,bg='#F1F5F9',highlightthickness=0,height=410)
        self.canvas.pack(fill='both',expand=True,padx=12,pady=4)
        self.canvas.bind('<Configure>',lambda _:self.draw())
        self.canvas.bind('<ButtonPress-1>',self.start_drag); self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<MouseWheel>',self.wheel)
        self.section=tk.Canvas(self,bg='#FFFFFF',highlightthickness=1,highlightbackground='#DEE6EF',height=174)
        self.section.pack(fill='x',padx=12,pady=(4,6)); self.section.bind('<Configure>',lambda _:self.draw_section())
        hint=ttk.Label(self,text=tr('preview_help'),foreground='#607185'); hint.pack(pady=(0,8)); self.text_widgets.append((hint,'preview_help'))
        self.render_enabled.trace_add('write',self.on_render_toggle)

    def on_render_toggle(self,*_):
        enabled=self.render_enabled.get(); self.last=None
        for control in self.view_controls: control.configure(state='normal' if enabled else 'disabled')
        if enabled: self._prepare_model()
        else:
            self.polygons=[]; self._prepared_model=None; self.photo=None
        self.draw(); self.draw_section()

    def language_changed(self):
        for widget,key in self.text_widgets: widget.configure(text=self.tr(key))
        self.draw(); self.draw_section()

    def set_view(self,yaw,pitch):
        if not self.render_enabled.get(): return
        self.yaw,self.pitch,self.zoom=yaw,pitch,1; self.draw()
    def start_drag(self,e): self.last=(e.x,e.y) if self.render_enabled.get() else None
    def drag(self,e):
        if not self.render_enabled.get(): return
        if self.last:
            self.yaw+=(e.x-self.last[0])*.5; self.pitch=max(-88,min(90,self.pitch+(e.y-self.last[1])*.5)); self.last=(e.x,e.y); self.draw()
    def wheel(self,e):
        if not self.render_enabled.get(): return
        self.zoom=max(.15,min(8,self.zoom*(1.1 if e.delta>0 else 1/1.1))); self.draw()

    def set_model(self,model):
        self.model=model; self.polygons=[]; self._prepared_model=None
        if self.render_enabled.get(): self._prepare_model()
        self.draw(); self.draw_section()

    def _prepare_model(self):
        if not self.render_enabled.get() or self._prepared_model is self.model: return
        model=self.model; self.polygons=[]
        if model:
            lo,hi=model.bounds(); self.center=c.mul(c.add(lo,hi),.5)
            for part,(v,f) in model.meshes():
                color=part.xml.find('color'); color=color.get('hex','8193A5')[:6] if color is not None else '8193A5'
                rgb=tuple(int(color[i:i+2],16) for i in (0,2,4)); groups={}
                # Merge coplanar native triangles on each generated convex part for a responsive preview.
                # Imported 701 keeps its actual triangles, including non-planar side diagonals.
                merge=part.xml.get('id')=='0'
                for index,(a,b,d) in enumerate(f):
                    nn=c.cross(c.sub(v[b],v[a]),c.sub(v[d],v[a])); length=c.norm(nn)
                    if length<1e-13: continue
                    nn=c.mul(nn,1/length); plane=c.dot(nn,c.sub(v[a],self.center))
                    key=tuple(round(x,7) for x in (*nn,plane)) if merge else (index,)
                    entry=groups.setdefault(key,[nn,{}])
                    for j in (a,b,d): entry[1][tuple(round(t,10) for t in v[j])]=v[j]
                for nn,points in groups.values():
                    points=list(points.values()); center=c.mul(tuple(map(sum,zip(*points))),1/len(points))
                    if len(points)>3:
                        ex=c.unit(c.sub(points[0],center)); ey=c.cross(nn,ex)
                        points.sort(key=lambda p:math.atan2(c.dot(c.sub(p,center),ey),c.dot(c.sub(p,center),ex)))
                    light=.56+.44*abs(c.dot(nn,c.unit((-.45,.8,.4))))
                    shade='#'+''.join(f'{min(255,int(t*light)):02x}' for t in rgb)
                    self.polygons.append((points,shade))
        self._prepared_model=model

    def draw(self):
        cv=self.canvas; cv.delete('all'); w,h=max(10,cv.winfo_width()),max(10,cv.winfo_height())
        if not self.render_enabled.get():
            self.photo=None
            cv.create_text(w/2,h/2,text=self.tr('preview_paused'),fill='#7B8BA0',font=('Microsoft YaHei UI',13),width=max(100,w-40)); return
        if not self.model:
            cv.create_text(w/2,h/2,text=self.tr('preview_empty'),fill='#7B8BA0',font=('Microsoft YaHei UI',14)); return
        ya,pa=math.radians(self.yaw),math.radians(self.pitch); cy,sy,cp,sp=math.cos(ya),math.sin(ya),math.cos(pa),math.sin(pa)
        def project(p):
            x,y,z=c.sub(p,self.center); xx=cy*x+sy*z; zz=-sy*x+cy*z
            return xx,cp*y-sp*zz,sp*y+cp*zz
        from PIL import Image,ImageTk
        rw=min(w,680); rh=max(10,round(h*rw/w))
        picture=c.raster_image(self.model,rw,rh,self.yaw,self.pitch,self.zoom,transparent=False,polygons=self.polygons,edges=self.edges.get())
        if (rw,rh)!=(w,h): picture=picture.resize((w,h),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(picture,master=cv); cv.create_image(0,0,anchor='nw',image=self.photo)
        counts=self.model.counts(); lo,hi=self.model.bounds(); dims=[hi[i]-lo[i] for i in range(3)]
        cv.create_text(14,14,anchor='nw',text=self.tr('counts',zero=counts['0'],vertex=counts['701']),fill='#33465C',font=('Microsoft YaHei UI',10))
        cv.create_text(14,h-15,anchor='sw',text=self.tr('dimensions',dims=' × '.join(f'{x:.4g}' for x in dims)),fill='#52667E',font=('Microsoft YaHei UI',9))
        # Orientation triad.
        for label,p,color in [('X',(1,0,0),'#CC5C66'),('Y',(0,1,0),'#48A67C'),('Z',(0,0,1),'#4B83CE')]:
            ax,ay,_=project(c.add(self.center,p)); x,y=w-52+ax*25,h-47-ay*25
            cv.create_line(w-52,h-47,x,y,fill=color,width=2,arrow='last'); cv.create_text(x,y-9,text=label,fill=color)

    def draw_section(self):
        cv=self.section; cv.delete('all'); w,h=max(10,cv.winfo_width()),174
        if not self.render_enabled.get():
            cv.create_text(14,18,anchor='nw',text=self.tr('section_paused'),fill='#61748B',font=('Microsoft YaHei UI',9)); return
        if not self.model or 'body_outer_radius' not in self.model.info:
            cv.create_text(14,18,anchor='nw',text=self.tr('section_fallback'),fill='#61748B',font=('Microsoft YaHei UI',9)); return
        d=self.model.info; rb,rt,t,H,B=d['body_outer_radius'],d['top_outer_radius'],d['thickness'],d['height'],d['lip_height']
        cv.create_text(14,12,anchor='nw',text=self.tr('section'),fill='#33465C',font=('Microsoft YaHei UI',10,'bold'))
        ri=d.get('body_inner_radius',rb-t); rti=d.get('top_inner_radius',rt-t)
        minr=min(ri,rti); maxr=max(rb,rt); fit=min((w-200)/max(maxr-minr,.05),108/(H+B)); xmid=(minr+maxr)/2
        def pp(r,y): return (w*.44+(r-xmid)*fit,146-y*fit)
        body=[pp(ri,0),pp(rb,0),pp(rb,H),pp(ri,H)]
        cv.create_polygon(body,fill='#74899D',outline='#42566E',width=1.2)
        if B>0: cv.create_polygon([pp(ri,H),pp(rb,H),pp(rt,H+B),pp(rti,H+B)],fill='#D2AE71',outline='#93723F',width=1.2)
        y=H*.42; a,b=pp(ri,y),pp(rb,y)
        cv.create_line(b[0],b[1],a[0],a[1],fill='#B54857',width=2,arrow='last')
        cv.create_text(w-15,51,anchor='ne',text=self.tr('section_dims',t=f'{t:.5g}',rb=f'{rb:.5g}',ri=f'{ri:.5g}',rt=f'{rt:.5g}',rti=f'{rti:.5g}',tilt=f'{d["tilt"]:+.4g}'),fill='#52667E',justify='right',font=('Microsoft YaHei UI',9))
        cv.create_text(14,157,anchor='sw',text=self.tr('section_note'),fill='#748399',font=('Microsoft YaHei UI',8))


class App:
    def __init__(self,root):
        self.root=root; self.model=None; self.scaled_root=None; self.scale_source=None; self.timer=None; self.ready=False; self.vars={}; self.last_error=''; self.tr=Translator(); self.text_widgets=[]; self.combos=[]; self.point_groups=None; self.valid=False
        self.template_source=None; self.template_choices_list=[]; self.input_widgets={}
        root.title(self.tr('app_title')); root.geometry('1340x890'); root.minsize(1180,820)
        style=ttk.Style(root); style.theme_use('clam')
        style.configure('.',font=('Microsoft YaHei UI',10)); style.configure('TFrame',background='#F8FAFC')
        style.configure('TLabel',background='#F8FAFC',foreground='#24364B'); style.configure('Heading.TLabel',font=('Microsoft YaHei UI',13,'bold'))
        style.configure('Title.TLabel',font=('Microsoft YaHei UI',18,'bold')); style.configure('TButton',padding=(10,6)); style.configure('Accent.TButton',background='#244D73',foreground='white')
        style.map('Accent.TButton',background=[('active','#34698F')]); style.configure('TNotebook.Tab',padding=(7,8),font=('Microsoft YaHei UI',9))
        head=ttk.Frame(root,padding=(20,14)); head.pack(fill='x')
        self.label(head,'title',style='Title.TLabel').pack(side='left')
        self.label(head,'subtitle',foreground='#6B7F95').pack(side='left',padx=18)
        self.button(head,'help',self.show_help).pack(side='right',padx=8)
        self.lang_combo=ttk.Combobox(head,values=['中文','English'],state='readonly',width=10); self.lang_combo.current(0); self.lang_combo.pack(side='right'); self.lang_combo.bind('<<ComboboxSelected>>',self.language_changed)
        main=ttk.Frame(root,padding=(14,0,14,0)); main.pack(fill='both',expand=True)
        left=ttk.Frame(main,width=440); left.pack(side='left',fill='y',padx=(0,10)); left.pack_propagate(False)
        self.preview=Preview(main,self.tr); self.preview.pack(side='right',fill='both',expand=True)
        mode=ttk.Frame(left); mode.pack(fill='x',padx=6,pady=(5,10)); self.label(mode,'part_mode').pack(anchor='w')
        self.mode_combo=self.combo(mode,['mixed','all0','all701']); self.mode_combo.pack(fill='x',pady=(3,0))
        self.book=ttk.Notebook(left); self.book.pack(fill='both',expand=True)
        self.tabs=[]; panels=[]; self.param_scrolls=[]
        for key in ['ring_tab','rod_tab','wall_tab','scale_tab','template_tab']:
            page=ttk.Frame(self.book); self.book.add(page,text=self.tr(key)); self.tabs.append((page,key))
            scroll=ttk.Scrollbar(page,orient='vertical'); scroll.pack(side='right',fill='y')
            cv=tk.Canvas(page,bg='#F8FAFC',highlightthickness=0,width=410,height=420,yscrollcommand=scroll.set); cv.pack(fill='both',expand=True); scroll.configure(command=cv.yview)
            frame=ttk.Frame(cv,padding=10); handle=cv.create_window((0,0),window=frame,anchor='nw')
            self.param_scrolls.append((cv,frame))
            frame.bind('<Configure>',lambda e,canvas=cv:canvas.configure(scrollregion=canvas.bbox('all')))
            cv.bind('<Configure>',lambda e,canvas=cv,handle=handle:canvas.itemconfigure(handle,width=e.width))
            cv.bind('<MouseWheel>',lambda e,canvas=cv:canvas.yview_scroll(-1 if e.delta>0 else 1,'units'))
            panels.append(frame)
        ring,rod,wall,scale,template=panels
        self.shape_combo=self.field_combo(ring,'shape',['circle','ellipse_axes','ellipse_e'])
        for key,label,value,unit in [('r_R','outer_radius','2','m'),('r_t','thickness','0.1','m'),('r_H','body_height','1','m'),('r_n','segments','36','')]: self.field(ring,key,label,value,unit)
        self.field(ring,'r_b','minor_axis','1.3','m'); self.field(ring,'r_e','eccentricity','0.7','')
        self.major_combo=self.field_combo(ring,'major_direction',['major_z','major_x'])
        self.radius_combo=self.field_combo(ring,'radius_reference',['radius_max','radius_body'])
        self.direction_combo=self.field_combo(ring,'lip_direction',['outside','inside','upright','none'])
        self.field(ring,'r_lip','lip_height','0.3','m'); self.field(ring,'r_tilt','tilt','25','°'); self.field(ring,'r_start','start_angle','0','°')
        self.button(ring,'sample_ref',self.reference_preset).grid(row=ring.grid_size()[1],column=0,columnspan=3,sticky='ew',pady=(9,5))
        self.button(ring,'ellipse_preset',self.ellipse_preset).grid(row=ring.grid_size()[1],column=0,columnspan=3,sticky='ew',pady=(3,5))
        self.button(ring,'export_variants',self.export_variants).grid(row=ring.grid_size()[1],column=0,columnspan=3,sticky='ew',pady=(3,5))
        self.note(ring,'ring_note')
        self.field(rod,'rod_r','radius','0.01','m'); self.field(rod,'rod_n','rod_sides','24','')
        self.points=tk.Text(rod,height=9,width=29,font=('Consolas',10),wrap='none',undo=True,relief='solid',bd=1)
        self.points.grid(row=rod.grid_size()[1],column=0,columnspan=3,sticky='ew',pady=8); self.points.insert('1.0','0, 0, 0\n-3, 4, 0'); self.points.bind('<KeyRelease>',self.points_changed)
        self.note(rod,'rod_note'); self.button(rod,'load_locator',self.load_locators).grid(row=rod.grid_size()[1],column=0,columnspan=3,sticky='ew',pady=8); self.note(rod,'locator_note')
        for key,label,value,unit in [('w_L','wall_length','4','m'),('w_f','front_width','2','m'),('w_b','back_width','3','m'),('w_t','thickness','0.1','m'),('w_h','wall_height','1','m')]: self.field(wall,key,label,value,unit)
        self.note(wall,'wall_note')
        self.button(scale,'choose_file',self.choose_scale).grid(row=0,column=0,columnspan=3,sticky='ew',pady=5)
        self.source_label=self.label(scale,'no_file',wraplength=345,foreground='#61748B'); self.source_label.grid(row=1,column=0,columnspan=3,sticky='w',pady=(3,14))
        self.field(scale,'s_factor','factor','1.1','×')
        self.label(scale,'pivot').grid(row=scale.grid_size()[1],column=0,columnspan=3,sticky='w',pady=(8,3))
        for axis in 'xyz': self.field(scale,'s_'+axis,axis.upper(),'0','m',literal=True)
        self.button(scale,'save_scaled',self.export_scaled).grid(row=scale.grid_size()[1],column=0,columnspan=3,sticky='ew',pady=12); self.note(scale,'scale_note')
        self.button(template,'choose_template',self.choose_template).grid(row=0,column=0,columnspan=3,sticky='ew',pady=5)
        self.template_label=self.label(template,'no_file',wraplength=380,foreground='#61748B'); self.template_label.grid(row=1,column=0,columnspan=3,sticky='w',pady=7)
        self.label(template,'template_piece').grid(row=2,column=0,sticky='w',pady=5)
        self.template_piece=ttk.Combobox(template,values=[self.tr('all_parts')],state='readonly',width=20); self.template_piece.current(0); self.template_piece.grid(row=2,column=1,columnspan=2,sticky='ew'); self.template_piece.bind('<<ComboboxSelected>>',self.schedule)
        self.template_method=self.field_combo(template,'template_method',['template_fit','template_copy'])
        self.template_shape=self.field_combo(template,'shape',['circle','ellipse_axes','ellipse_e']); self.template_shape.current(1)
        self.field(template,'t_a','outer_radius','4.465501','m'); self.field(template,'t_b','minor_axis','3.319507','m'); self.field(template,'t_e','eccentricity','0.6688835755',''); self.field(template,'t_n','segments','30','')
        self.template_major=self.field_combo(template,'major_direction',['major_z','major_x'])
        self.template_axis=self.field_combo(template,'template_axis',['auto_axis','x_axis','z_axis']); self.note(template,'template_note')
        common=ttk.LabelFrame(left,text=self.tr('material'),padding=8); common.pack(fill='x',padx=4,pady=(10,4)); self.text_widgets.append((common,'material'))
        self.field(common,'color','body_color','6F7E8C',''); self.field(common,'lip_color','lip_color','D2AE71',''); self.field(common,'armor','armor','5','')
        self.physics=tk.BooleanVar(value=False); self.physics.trace_add('write',self.schedule)
        physics=ttk.Checkbutton(common,text=self.tr('physics'),variable=self.physics); physics.grid(row=3,column=0,columnspan=3,sticky='w',pady=4); self.text_widgets.append((physics,'physics'))
        origin=ttk.Frame(left); origin.pack(fill='x',padx=6,pady=(7,4)); self.label(origin,'origin',font=('Microsoft YaHei UI',9)).pack(anchor='w')
        row=ttk.Frame(origin); row.pack(fill='x',pady=3)
        for axis in 'xyz':
            ttk.Label(row,text=axis.upper()).pack(side='left',padx=(3,4)); ttk.Entry(row,textvariable=self.variable('o_'+axis,'0'),width=9).pack(side='left',padx=(0,8))
        self.summary=tk.StringVar(value=''); ttk.Label(left,textvariable=self.summary,wraplength=380,foreground='#5F738B',font=('Microsoft YaHei UI',9)).pack(fill='x',padx=6,pady=(6,8))
        bottom=ttk.Frame(root,padding=(20,9)); bottom.pack(fill='x')
        self.button(bottom,'refresh',self.generate).pack(side='left')
        self.export_buttons=[]
        for key,callback in [('append',self.append_ship),('export_zip',self.export_zip),('export_na',self.export_ship)]:
            b=self.button(bottom,key,callback,style='Accent.TButton' if key=='export_na' else 'TButton'); b.pack(side='right',padx=5); self.export_buttons.append(b)
        self.status=tk.StringVar(value=self.tr('initial_status')); ttk.Label(root,textvariable=self.status,wraplength=1210,padding=(20,7),foreground='#52677F').pack(fill='x')
        self.book.bind('<<NotebookTabChanged>>',self.schedule)
        for canvas,panel in self.param_scrolls:
            def bind_scroll(widget,cv=canvas):
                if widget.winfo_class()!='Text':
                    def wheel(event,target=cv): target.yview_scroll(-1 if event.delta>0 else 1,'units'); return 'break'
                    widget.bind('<MouseWheel>',wheel)
                for child in widget.winfo_children(): bind_scroll(child,cv)
            bind_scroll(panel)
        self.ready=True; self.generate()

    def label(self,parent,key,**kwargs):
        w=ttk.Label(parent,text=self.tr(key),**kwargs); self.text_widgets.append((w,key)); return w
    def button(self,parent,key,callback,**kwargs):
        w=ttk.Button(parent,text=self.tr(key),command=callback,**kwargs); self.text_widgets.append((w,key)); return w
    def variable(self,key,value):
        if key not in self.vars:
            self.vars[key]=tk.StringVar(value=value); self.vars[key].trace_add('write',self.schedule)
        return self.vars[key]
    def field(self,parent,key,label,value,unit,literal=False):
        row=parent.grid_size()[1]
        w=ttk.Label(parent,text=label) if literal else self.label(parent,label)
        w.grid(row=row,column=0,sticky='w',padx=(0,8),pady=5)
        entry=ttk.Entry(parent,textvariable=self.variable(key,value),width=17); entry.grid(row=row,column=1,sticky='ew',pady=5); self.input_widgets[key]=entry
        ttk.Label(parent,text=unit,foreground='#75879C').grid(row=row,column=2,sticky='w',padx=4); parent.columnconfigure(1,weight=1)
    def combo(self,parent,keys):
        w=ttk.Combobox(parent,values=[self.tr(k) for k in keys],state='readonly',width=20); w.current(0); w.bind('<<ComboboxSelected>>',self.schedule); self.combos.append((w,keys)); return w
    def field_combo(self,parent,label,keys):
        row=parent.grid_size()[1]; self.label(parent,label).grid(row=row,column=0,sticky='w',pady=5)
        w=self.combo(parent,keys); w.grid(row=row,column=1,columnspan=2,sticky='ew',pady=5); return w
    def note(self,parent,key):
        self.label(parent,key,wraplength=345,foreground='#6B7E94',font=('Microsoft YaHei UI',9)).grid(row=parent.grid_size()[1],column=0,columnspan=3,sticky='w',pady=(10,4))
    def val(self,key): return c.number(self.vars[key].get())
    def mode(self): return ('mixed','0','701')[self.mode_combo.current()]
    def mat(self,lip=False): return c.Material(self.vars['lip_color' if lip else 'color'].get(),self.val('armor'),bool(self.physics.get()))
    def origin(self): return tuple(self.val('o_'+axis) for axis in 'xyz')
    def schedule(self,*_):
        if not self.ready: return
        if self.timer: self.root.after_cancel(self.timer)
        self.timer=self.root.after(280,self.generate)
    def points_changed(self,*_): self.point_groups=None; self.schedule()

    def generate(self):
        if self.timer: self.root.after_cancel(self.timer); self.timer=None
        if not self.ready: return
        self.scaled_root=None; self.valid=False
        try:
            tab=self.book.index('current'); mode=self.mode()
            if tab==0:
                direction=self.direction_combo.current(); tilt=abs(self.val('r_tilt'))*(1 if direction==0 else -1 if direction==1 else 0)
                lip=self.val('r_lip') if direction!=3 else 0
                n=self.val('r_n')
                if n!=int(n): raise ValueError('圆环段数须为 3 到 720 的整数')
                shape=self.shape_combo.current()
                self.input_widgets['r_b'].configure(state='normal' if shape==1 else 'disabled'); self.input_widgets['r_e'].configure(state='normal' if shape==2 else 'disabled')
                if shape==0:
                    m=c.make_ring(self.val('r_R'),self.val('r_t'),self.val('r_H'),int(n),lip,tilt,mode,
                                  ('maximum','body')[self.radius_combo.current()],self.origin(),self.val('r_start'),self.mat(),self.mat(True))
                else:
                    a,b,e=patterns.ellipse_axes(self.val('r_R'),self.val('r_b') if shape==1 else None,self.val('r_e') if shape==2 else None)
                    m=patterns.make_ellipse(a,b,height=self.val('r_H'),thickness=self.val('r_t'),segments=int(n),lip_height=lip,tilt=tilt,
                                           mode=mode,radius_reference=('maximum','body')[self.radius_combo.current()],major_axis=('z','x')[self.major_combo.current()],
                                           center=self.origin(),angle=self.val('r_start'),material=self.mat(),lip_material=self.mat(True))
            elif tab==1:
                n=self.val('rod_n')
                if n!=int(n): raise ValueError('701 圆杆分边数须为 8 到 96 的偶数')
                groups=self.point_groups or [c.parse_points(self.points.get('1.0','end'))]
                rods=[c.make_rods(points,self.val('rod_r'),mode,int(n),self.mat()) for points in groups if len(points)>=2]
                if not rods: raise ValueError('杆件须有 2 到 500 个点')
                m=c.Model([p for rod in rods for p in rod.parts],'端点圆杆',dict(groups=len(rods))).validate()
            elif tab==2:
                m=c.make_perimeter(self.val('w_L'),self.val('w_f'),self.val('w_b'),self.val('w_t'),self.val('w_h'),mode,self.origin(),self.mat())
            elif tab==3:
                if not self.scale_source:
                    self.model=None; self.preview.set_model(None); self.status.set(self.tr('choose_scale_first')); self.set_export_state(False); return
                self.scaled_root,m=c.scale_document(self.scale_source,self.val('s_factor'),tuple(self.val('s_'+axis) for axis in 'xyz'))
            else:
                if not self.template_source:
                    self.model=None; self.preview.set_model(None); self.status.set(self.tr('template_missing')); self.set_export_state(False); return
                shape=self.template_shape.current(); a=self.val('t_a')
                if shape==0: b=a
                else: a,b,_=patterns.ellipse_axes(a,self.val('t_b') if shape==1 else None,self.val('t_e') if shape==2 else None)
                self.input_widgets['t_b'].configure(state='normal' if shape==1 else 'disabled'); self.input_widgets['t_e'].configure(state='normal' if shape==2 else 'disabled')
                n=self.val('t_n')
                if n!=int(n): raise ValueError('椭圆分段数须为 8 到 720 的整数')
                selected=self.template_piece.current()
                m=patterns.make_template_pattern(self.template_source,major=a,minor=b,segments=int(n),shape='circle' if shape==0 else 'ellipse',
                    major_axis=('z','x')[self.template_major.current()],angle=self.val('r_start'),center=self.origin(),
                    part_index=None if selected==0 else selected-1,axis=('auto','x','z')[self.template_axis.current()],
                    method=('fit','copy')[self.template_method.current()])
            self.model=m; self.valid=True
            self.preview.set_model(m if sum(m.counts().values()) else None); self.last_error=''; self.set_export_state(tab!=3)
            counts=m.counts(); lo,hi=m.bounds(); dims=' × '.join(f'{hi[i]-lo[i]:.5g}' for i in range(3))
            self.status.set(self.tr('valid_status',title=self.tr.model_title(m.title),count=len(m.parts),zero=counts['0'],vertex=counts['701'],dims=dims))
            if tab==0:
                d=m.info
                if d.get('shape')=='ellipse': self.summary.set(self.tr('ellipse_status',a=f'{d["major"]:.6g}',b=f'{d["minor"]:.6g}',e=f'{d["eccentricity"]:.6g}'))
                else: self.summary.set(self.tr('ring_status',rb=f'{d["body_outer_radius"]:.5g}',ri=f'{d["body_inner_radius"]:.5g}',rt=f'{d["top_outer_radius"]:.5g}',rti=f'{d["top_inner_radius"]:.5g}'))
            elif tab==4:
                d=m.info; self.summary.set(self.tr('template_status',source=d['source_parts'],copies=d['segments'],a=f'{d["major"]:.5g}',b=f'{d["minor"]:.5g}',e=f'{d["eccentricity"]:.5g}'))
            elif tab==3 and m.info.get('unsupported_preview'):
                self.summary.set(self.tr('unknown_preview',count=m.info['unsupported_preview']))
            else: self.summary.set('')
        except Exception as error:
            self.valid=False; self.last_error=str(error); self.status.set(self.tr('invalid_status',error=self.tr.error(error))); self.summary.set(''); self.set_export_state(False)
            self.preview.set_model(None)

    def set_export_state(self,enabled):
        for b in self.export_buttons: b.configure(state='normal' if enabled else 'disabled')

    def language_changed(self,*_):
        self.tr.lang='en' if self.lang_combo.current()==1 else 'zh'; self.root.title(self.tr('app_title'))
        for widget,key in self.text_widgets: widget.configure(text=self.tr(key))
        for widget,keys in self.combos:
            index=widget.current(); widget.configure(values=[self.tr(k) for k in keys]); widget.current(max(0,index))
        for frame,key in self.tabs: self.book.tab(frame,text=self.tr(key))
        if self.scale_source: self.source_label.configure(text=str(self.scale_source))
        if self.template_source:
            self.template_label.configure(text=str(self.template_source)); index=self.template_piece.current()
            self.template_piece.configure(values=[self.tr('all_parts')]+[f'{pid} — {kind}' for pid,kind in self.template_choices_list]); self.template_piece.current(max(0,index))
        self.preview.language_changed()
        if hasattr(self,'help_text') and self.help_text.winfo_exists():
            self.help_text.configure(state='normal'); self.help_text.delete('1.0','end'); self.help_text.insert('1.0',self.tr.help()); self.help_text.configure(state='disabled'); self.help_window.title(self.tr('help'))
        self.generate()

    def show_help(self):
        if hasattr(self,'help_window') and self.help_window.winfo_exists(): self.help_window.lift(); return
        self.help_window=tk.Toplevel(self.root); self.help_window.title(self.tr('help')); self.help_window.geometry('850x740')
        frame=ttk.Frame(self.help_window,padding=14); frame.pack(fill='both',expand=True)
        scroll=ttk.Scrollbar(frame); scroll.pack(side='right',fill='y')
        self.help_text=tk.Text(frame,wrap='word',font=('Microsoft YaHei UI',11),padx=16,pady=16,yscrollcommand=scroll.set,relief='flat')
        self.help_text.pack(fill='both',expand=True); scroll.configure(command=self.help_text.yview)
        self.help_text.insert('1.0',self.tr.help()); self.help_text.configure(state='disabled')

    def reference_preset(self):
        self.ready=False
        for k,v in dict(r_R='1.1022',r_t='0.11042',r_H='1',r_n='36',r_lip='0.1',r_tilt='atan(0.11042/0.1)',r_start='0').items(): self.vars[k].set(v)
        self.shape_combo.current(0); self.radius_combo.current(1); self.direction_combo.current(0); self.mode_combo.current(1); self.ready=True; self.generate()

    def ellipse_preset(self):
        self.ready=False
        for k,v in dict(r_R='4.465501127',r_b='3.319506974',r_e='0.6688835755',r_H='14.626501',r_t='0.17',r_n='30',r_lip='0.7',r_tilt='25',r_start='0').items(): self.vars[k].set(v)
        self.shape_combo.current(2); self.major_combo.current(0); self.radius_combo.current(1); self.direction_combo.current(0); self.mode_combo.current(2); self.ready=True; self.generate()

    def choose_template(self):
        path=filedialog.askopenfilename(title=self.tr('choose_template'),filetypes=[('NavalArt','*.na *.napart')])
        if not path: return
        try:
            choices=patterns.template_choices(path)
            if not choices: raise ValueError(self.tr('template_missing'))
            self.template_source=Path(path); self.template_choices_list=choices; self.template_label.configure(text=path)
            self.template_piece.configure(values=[self.tr('all_parts')]+[f'{pid} — {kind}' for pid,kind in choices]); self.template_piece.current(1)
            self.generate()
        except Exception as error: self.fail(error)

    def choose_scale(self):
        path=filedialog.askopenfilename(title=self.tr('choose_file'),filetypes=[('NavalArt XML','*.na *.napart'),('XML','*.xml')])
        if not path: return
        try:
            _,node=c.read_document(path); self.scale_source=Path(path); self.source_label.configure(text=path); self.ready=False
            for axis in 'xyz': self.vars['s_'+axis].set(node.get('Center'+axis.upper(),'0') if node.tag=='customPart' else '0')
            self.ready=True; self.generate()
        except Exception as error: self.fail(error)

    def load_locators(self):
        path=filedialog.askopenfilename(title=self.tr('select_ship'),filetypes=[('NavalArt','*.na *.napart')])
        if not path: return
        try:
            groups=[points for _,points in c.locator_points(path) if len(points)>=2]
            if not groups: raise ValueError(self.tr('no_locator'))
            self.points.delete('1.0','end')
            for i,points in enumerate(groups):
                self.points.insert('end',f'# {i+1}\n'+'\n'.join(', '.join(c.fmt(v) for v in p) for p in points)+'\n\n')
            self.point_groups=groups; self.generate(); self.summary.set(self.tr('locator_found',groups=len(groups),points=sum(map(len,groups))))
        except Exception as error: self.fail(error)

    def ready_model(self):
        self.generate()
        if not self.valid or not self.model: raise ValueError(self.last_error or self.tr('choose_scale_first'))
        if self.book.index('current')==3: raise ValueError(self.tr('use_scale_export'))
        return self.model

    def done(self,path): messagebox.showinfo(self.tr('saved'),self.tr('saved_message',path=path),parent=self.root)
    def fail(self,error): messagebox.showerror(self.tr('error'),self.tr.error(error),parent=self.root)

    def export_ship(self):
        try:
            m=self.ready_model(); path=filedialog.asksaveasfilename(title=self.tr('save_ship'),defaultextension='.na',initialfile=m.title+'.na',filetypes=[('NavalArt','*.na')])
            if path: Path(path).write_bytes(c.xml_bytes(c.ship_document(m))); self.done(path)
        except Exception as error: self.fail(error)

    def export_zip(self):
        try:
            m=self.ready_model(); path=filedialog.asksaveasfilename(title=self.tr('save_component'),defaultextension='.zip',initialfile=m.title+'.zip',filetypes=[('ZIP','*.zip')])
            if path: Path(path).write_bytes(c.component_zip(m,Path(path).stem)); self.done(path)
        except Exception as error: self.fail(error)

    def export_variants(self):
        selected=self.direction_combo.current()
        try:
            models=[]
            for index,name in [(0,'Outward'),(1,'Inward')]:
                self.direction_combo.current(index); self.generate()
                if not self.valid: raise ValueError(self.last_error)
                models.append((name,self.model))
            folder=filedialog.askdirectory(title=self.tr('variant_folder'))
            if not folder: return
            target=Path(folder)/'Native_Structure_Variants'; number=1
            while target.exists(): number+=1; target=Path(folder)/f'Native_Structure_Variants_{number}'
            target.mkdir()
            for name,model in models:
                (target/(name+'.na')).write_bytes(c.xml_bytes(c.ship_document(model)))
                (target/(name+'.zip')).write_bytes(c.component_zip(model,name))
            self.done(str(target))
        except Exception as error: self.fail(error)
        finally: self.direction_combo.current(selected); self.generate()

    def append_ship(self):
        try:
            m=self.ready_model(); src=filedialog.askopenfilename(title=self.tr('select_ship'),filetypes=[('NavalArt','*.na')])
            if not src: return
            root,report=c.append_document(src,m)
            dst=filedialog.asksaveasfilename(title=self.tr('save_copy'),initialfile=Path(src).stem+' + '+m.title+'.na',defaultextension='.na',filetypes=[('NavalArt','*.na')])
            if not dst: return
            if Path(src).resolve()==Path(dst).resolve(): raise ValueError(self.tr('copy_required'))
            Path(dst).write_bytes(c.xml_bytes(root,pretty=False))
            messagebox.showinfo(self.tr('saved'),self.tr('append_saved',count=report['added_parts'],group=self.tr('group_added' if report['new_group'] else 'group_full'),path=dst),parent=self.root)
        except Exception as error: self.fail(error)

    def export_scaled(self):
        try:
            self.generate()
            if self.scaled_root is None or not self.valid: raise ValueError(self.last_error or self.tr('choose_scale_first'))
            suffix=self.scale_source.suffix; path=filedialog.asksaveasfilename(title=self.tr('save_copy'),initialfile=self.scale_source.stem+' scaled'+suffix,defaultextension=suffix,filetypes=[('NavalArt','*.na *.napart')])
            if not path: return
            if Path(path).resolve()==self.scale_source.resolve(): raise ValueError(self.tr('copy_required'))
            Path(path).write_bytes(c.xml_bytes(self.scaled_root,pretty=False)); self.done(path)
        except Exception as error: self.fail(error)


def run():
    root=tk.Tk(); App(root); root.mainloop()
