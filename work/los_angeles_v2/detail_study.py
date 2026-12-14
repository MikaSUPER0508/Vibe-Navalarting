from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

DIR = Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent/'los_angeles_20261128'))
from study import load, components, indices
from sections import section


archive = Path(sys.argv[1])
vertices, uv, objects, textures, digest = load(archive)
obj_groups = {name:components(vertices, faces) for name,faces in objects.items()
              if name not in ('prop_6','crew_12')}
rng = np.random.default_rng(28)
palette = rng.integers(75,240,size=(100,3))
images = [
    ('deck',(2,0),1,(-53,54),(-7.5,7.5),['5'],13),
    ('fore_deck',(2,0),1,(24,49),(-6,6),['5'],38),
    ('sail_side',(2,1),0,(14,26),(4.7,13.5),['sail_surfaced_10','periscope_base_0',
      'periscope_1','radar_mast_2','esm_mast_3','masts_4','animatedflag_11'],77),
    ('sail_top',(2,0),1,(14,26),(-2.3,2.3),['sail_surfaced_10','periscope_base_0',
      'periscope_1','radar_mast_2','esm_mast_3','masts_4','animatedflag_11'],77),
    ('tail_top',(2,0),1,(-54,-44),(-7,7),['5','sternplanes_9'],76),
]
for label, axes, depth, zs, ys, names, scale in images:
    im = Image.new('RGB',(int((zs[1]-zs[0])*scale)+24,int((ys[1]-ys[0])*scale)+24),'#cbd5de')
    draw = ImageDraw.Draw(im)
    def frame(pts):
        return [(12+(z-zs[0])*scale,12+(ys[1]-y)*scale) for z,y in pts]
    layers, legend = [],[]
    for counter,name in enumerate(names):
        groups=obj_groups[name]
        for i,g in enumerate(groups):
            points=vertices[indices(g)]
            rgb=tuple(palette[(i+counter*11)%len(palette)].tolist())
            if i==0 and name in ('5','sail_surfaced_10'):
                rgb=(65,68,68)
            for triangle in points:
                layers.append((triangle[:,depth].mean(),triangle[:,axes],rgb))
            if not (i==0 and name in ('5','sail_surfaced_10')):
                center=points.reshape(-1,3).mean(0)[list(axes)]
                if zs[0]<center[0]<zs[1] and ys[0]<center[1]<ys[1]:
                    legend.append((center,str(i) if counter==0 else f'{counter}-{i}'))
    for _,point,col in sorted(layers,key=lambda layer:layer[0]):
        draw.polygon(frame(point),fill=col)
    for point,word in legend:
        x,y=frame([point])[0]
        draw.text((x,y),word,fill='white',stroke_width=1,stroke_fill='black')
    im.save(DIR/f'{label}.png')

for name,groups in obj_groups.items():
    if name not in ('5','rudders_7','sail_surfaced_10','sailplanes_8','sternplanes_9'):
        print(name,[(len(g),np.round(vertices[indices(g)].min((0,1)),2).tolist(),
                    np.round(vertices[indices(g)].max((0,1)),2).tolist()) for g in groups])
print('Cross sections of the fixed and moving tail plane, starboard')
for j, g in [(3,obj_groups['5'][3]),(1,obj_groups['sternplanes_9'][1])]:
    print(j)
    t=vertices[indices(g)]
    for x in (1.5,2,2.5,3,4,5,5.8,6.0,6.15,6.3,6.5):
        if t[:,:,0].min()<x<t[:,:,0].max():
            s=section(t,0,x,(2,1)).reshape(-1,2)
            print(x,np.round(s.min(0),3),np.round(s.max(0),3))
