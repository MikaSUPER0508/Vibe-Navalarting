from pathlib import Path
import sys,json,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import Polygon
from shapely.ops import unary_union,nearest_points
sys.path.insert(0,str(Path(__file__).parent.parent));from native_geometry import mesh
D=Path(__file__).parent
s=json.loads((D/'inspection.json').read_text())['source'][0];sv=np.array(s['v']);sf=np.array(s['f'])
src=unary_union([Polygon(t[:,[2,1]]) for t in sv[sf] if Polygon(t[:,[2,1]]).area>1e-10]).buffer(0)
ps=[]
for e in list(E.parse(D/'additions.xml').getroot())[:-1]:
 v,f=mesh(e)
 ps.extend(Polygon(t[:,[2,1]]) for t in v[f] if Polygon(t[:,[2,1]]).area>1e-10)
new=unary_union(ps).buffer(.00005).buffer(-.00005)
fig,ax=plt.subplots(figsize=(12,8),dpi=160)
x,y=src.exterior.xy;ax.plot(x,y,color='#d18c37',linewidth=2.1,label='OBJ source silhouette (15x)')
geoms=list(new.geoms) if hasattr(new,'geoms') else [new]
for i,g in enumerate(geoms):
 x,y=g.exterior.xy;ax.fill(x,y,color='#417fb4',alpha=.18);ax.plot(x,y,color='#216da8',linewidth=1.2,label='Native 0 blade silhouette' if i==0 else None)
ax.add_patch(plt.Rectangle((-129.3285-.369,-8.12),.738,4.295,color='#505050',alpha=.35,label='Extended circular stock'))
points=[src.exterior.interpolate(t,normalized=True) for t in np.linspace(0,1,2000)]
pt=max(points,key=lambda p:p.distance(new.boundary));near=nearest_points(pt,new.boundary)[1]
ax.plot([pt.x,near.x],[pt.y,near.y],color='red',linewidth=1.5);ax.scatter([pt.x,near.x],[pt.y,near.y],s=16,color='red');ax.annotate(f'Largest corner simplification ~{pt.distance(new.boundary):.3f} m',xy=(pt.x,pt.y),xytext=(-134.5,-11.25),arrowprops={'arrowstyle':'->','color':'red'},fontsize=10)
ax.set_aspect('equal');ax.set_xlabel('Native ship Z (m), positive toward bow');ax.set_ylabel('Native ship Y (m)');ax.set_xlim(-135.5,-124.8);ax.set_ylim(-11.7,-3.1);ax.grid(alpha=.2);ax.legend(loc='upper right');ax.set_title('Rudder side profile: nine native 0 lofts plus circular stock')
fig.tight_layout();fig.savefig(D/'profile_overlay.png');plt.close(fig)
print('max sampled outline corner',pt.x,pt.y,'distance',pt.distance(new.boundary))
