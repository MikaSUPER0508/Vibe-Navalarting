import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent/'alaska_v34'))
from survey_v34 import meshes, render_view, bytes_color, Image, ImageDraw, np

from bow_fair import native

def parts(path):
    return {int(p.get('instanceId')):p for p in ET.parse(path).findall('ship/part')}

def draw(path):
    p = parts(path)
    subset = {}
    for i,q in p.items():
        center = [float(q.find('position').get(n)) for n in 'xyz']
        if center[1]<4 or not 56<center[2]<79:
            continue
        subset[i] = q
    stock = np.load(D.parent/'alaska_cgn42_rails/stock.npz')
    data = meshes(subset,stock)
    tri = np.concatenate(list(data.values()))
    color = np.concatenate([np.tile(bytes_color(subset[i]),(len(t),1)) for i,t in data.items()])
    return [render_view(tri,color,[1,.23,-.06],[9.5,9.4,67],[5.3,2.8],95),
            render_view(tri,color,[.9,.57,-.53],[9.3,9.4,67],[5.3,2.8],95),
            render_view(tri,color,[-.9,.57,-.53],[-9.3,9.4,67],[5.3,2.8],95)]

if __name__=='__main__':
    before,after = (draw(D/n) for n in ('input.na','bow_candidate.na'))
    w,h = before[0].size
    canvas = Image.new('RGB',(w*2+12,h*3+74),'#172029')
    pen = ImageDraw.Draw(canvas)
    labels = ('Original bow bulwark','Faired bow bulwark')
    for j,(label,images) in enumerate(zip(labels,[before,after],strict=True)):
        x = j*(w+12)
        pen.text((x+12,11),label,fill='#e1edf4')
        for k,img in enumerate(images):
            canvas.paste(img,(x,34+k*(h+12)))
    canvas.save(D/'Bow_Comparison.png')
