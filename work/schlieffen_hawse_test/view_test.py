import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

from build_test import OUT, FINAL, BASELINE, HERE
from survey_test import PLAN, V7, resolved
from orbit_v7 import local_mesh, orbit_raster, cutaway, FONT


def external_handle(r):
    layout=dict(r)
    layout['circular_mouth']=dict(layout['circular_mouth'],instance='-1')
    layout['circular_deck_rim']=dict(layout['circular_deck_rim'],instance='-2')
    return layout


def layout_data(after):
    old=json.loads(PLAN.read_bytes())['regions'];stage=json.loads((HERE/'Construction.json').read_bytes())['stations']
    parts,_,meshes=resolved(FINAL if after else BASELINE,True)
    result=[]
    for k,value in old.items():
        row=external_handle(value) if after else dict(value)
        if after:
            row['pipe']=stage[k]['pipe']
            row['circular_mouth']=stage[k]['lip']
        result.append(local_mesh(k,row,parts,meshes))
    return result


def render_assets(overview=False):
    a=layout_data(False);b=layout_data(True);data=json.loads((HERE/'Construction.json').read_bytes())
    tpl=(V7/'orbit_view.html').read_text(encoding='utf8')
    tpl=tpl.replace('施里芬 V7 · 锚洞 3D 检查','施里芬 · 雷暴式锚洞 3D 试验').replace('MODEL_SHA',data['sha256'])
    encode=lambda p:json.dumps([x|{k:x[k].tolist() for k in ('t','c','k')} for x in p],separators=(',',':'))
    (OUT/'Hawse_Test_3D.html').write_text(tpl.replace('/*MODEL*/[]',encode(b)),encoding='utf8')
    cuts=[cutaway(x) for x in b]
    font=ImageFont.truetype(FONT,21);title=ImageFont.truetype(FONT,27)
    frames=[];samples=[]; angles=np.linspace(0.,2*np.pi,9 if overview else 36,endpoint=False)
    for ix,t in enumerate(angles):
        img=Image.new('RGB',(1218,864),'#101b28');d=ImageDraw.Draw(img)
        d.text((12,9),'SCHLIEFFEN  /  HAWSE TEST',font=title,fill='white')
        for j,(old,trial,cut,label) in enumerate(zip(a,b,cuts,('STARBOARD','PORT','STERN'))):
            x=14+402*j;mouth=np.asarray(trial['mouth']);deck=np.asarray(trial['deck'])
            az=trial['start']+.79*np.sin(t);pitch=trial['front']+.36*(.5-.5*np.cos(t))
            for row,(desc,model,target,yaw,tilt,zoom,light) in enumerate([
               ('V7',old,mouth,az,pitch,3.5,False),('TRIAL',trial,mouth,az,pitch,3.5,False),
               ('TRIAL CUTAWAY',cut,(mouth+deck)*.5,az+.18,.62+pitch*.22,5.7,True)]):
                y=49+270*row;d.text((x,y),desc+' / '+label,font=font,fill='#d2e6e9')
                img.paste(orbit_raster(model,target,yaw,tilt,zoom,highlight=light,size=(388,237)),(x,y+28))
        if ix in (0,2,4,6) if overview else ix in (0,8,18,28):
            samples.append(img.resize((609,432)))
        frames.append(img.resize((1015,720)))
    contact=Image.new('RGB',(1218,864),'#101b28')
    for w,frame in enumerate(samples):
        contact.paste(frame,((w%2)*609,(w//2)*432))
    contact.save(OUT/('Trial_Orbit_Draft.png' if overview else 'Hawse_Orbit_Review.png'))
    if not overview:
        frames[0].save(OUT/'Hawse_Orbit.gif',save_all=True,append_images=frames[1:],duration=95,loop=0)


if __name__=='__main__':
    import sys
    render_assets('--draft' in sys.argv)
