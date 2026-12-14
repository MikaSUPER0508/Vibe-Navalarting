from pathlib import Path
from functools import lru_cache
import sys,pickle,numpy as np
from shapely.geometry import LineString,Polygon,Point
from shapely.ops import unary_union
from shapely.strtree import STRtree
sys.path.insert(0,str(Path(__file__).parents[1]/'petro_v3_fair_ends'))
from topology import deck_profile
D=Path(__file__).parent;RAW=pickle.load(open(D.parent/'petro_v3_fair_ends'/'envelope.pkl','rb'))
TREE=STRtree([r['poly'] for r in RAW]);DOM=unary_union([r['poly'] for r in RAW]);ZD,YD=deck_profile()
anchor_y=np.interp([102.5,107.],ZD,YD);new_z=np.unique(np.r_[ZD,102.5,107.]);YD=np.interp(new_z,ZD,YD);ZD=new_z;mask=(ZD>=102.5)&(ZD<=107.);YD[mask]=np.interp(ZD[mask],[102.5,107.],anchor_y)
def deck(z):return float(np.interp(z,ZD,YD))
BELOW=Polygon([(-20,ZD[0]-1),(-20,ZD[-1]+1)]+[(y-.1,z) for y,z in zip(YD[::-1],ZD[::-1])])
CORE=DOM.intersection(BELOW);DECKLINE=DOM.intersection(LineString(np.c_[YD-.1,ZD]));BODY_ENDS=[CORE.bounds[1],CORE.bounds[3]];DECK_ENDS=[DECKLINE.bounds[1],DECKLINE.bounds[3]]
@lru_cache(None)
def stem_limits(y):
 y=float(y);line=LineString([(y,-120),(y,120)])
 hit=CORE.intersection(line)
 if hit.is_empty or y<CORE.bounds[0]+.0002:hit=CORE.intersection(line.buffer(.00002,cap_style='flat'))
 if hit.is_empty:raise ValueError(('Missing source height',y))
 return hit.bounds[1],hit.bounds[3]
def lines(g):
 if g.is_empty:return []
 if g.geom_type in ['LineString','Point']:return [g]
 return [x for child in getattr(g,'geoms',[]) for x in lines(child)]
@lru_cache(None)
def section(z):
 z=float(z);line=LineString([(-20,z),(20,z)]);segments=[]
 for idx in TREE.query(line.buffer(1e-7)):
  r=RAW[idx]
  for hit in lines(r['poly'].intersection(line)):
   if hit.geom_type=='Point':a=b=hit.x
   else:xy=np.array(hit.coords);a,b=xy[:,0].min(),xy[:,0].max()
   segments.append((a,b,float(r['plane'][0]),float(r['plane'][1]*z+r['plane'][2])))
 if not segments:raise ValueError(('Empty original section',z))
 bot=min(p[0] for p in segments);top=min(max(p[1] for p in segments),deck(z)-.1)
 if bot>top and bot-top<.00001:bot=top
 if bot>top:raise ValueError(('Outside original core',z,bot,top))
 return bot,top,segments
def width(y,z):
 bot,top,segments=section(float(z));y=float(np.clip(y,bot,top));hits=[a*np.clip(y,lo,hi)+b for lo,hi,a,b in segments if lo-1e-7<=y<=hi+1e-7]
 if not hits:
  near=min(segments,key=lambda p:max(p[0]-y,0,y-p[1]));lo,hi,a,b=near;hits=[a*np.clip(y,lo,hi)+b]
 return max(0.,max(hits))
def smoothstep(x):x=float(np.clip(x,0,1));return x*x*(3-2*x)
def fair_width(y,z):
 value=width(y,z)
 # Soften the actual aft chine in the height direction; keep its outline.
 bot,top,_=section(float(z));weight=(1.-smoothstep((z+90.)/25.))*smoothstep(min(y-bot,top-y)/.5)
 if weight>0 and .65<y<2.65:
  a,b=.65,2.65;fa,fb=width(a,z),width(b,z);da=(width(a+.02,z)-width(a-.02,z))/.04;db=(width(b+.02,z)-width(b-.02,z))/.04;t=(y-a)/(b-a)
  smooth=(2*t**3-3*t*t+1)*fa+(t**3-2*t*t+t)*(b-a)*da+(-2*t**3+3*t*t)*fb+(t**3-t*t)*(b-a)*db
  value=(1-weight)*value+weight*smooth
 return max(0.,value)
def knuckle(z,bot,top):
 x=width(top,z);k=top
 for _ in range(10):
  candidates=[lo for lo,hi,a,b in section(float(z))[2] if abs(a)<.003 and hi>=k-1e-6 and lo<k and abs(a*k+b-x)<.002]
  if not candidates:break
  q=max(bot,min(candidates))
  if k-q<1e-7:break
  k=q
 return max(bot,min(k,top))
def arc_nodes(z,a,b,parameters):
 if b-a<1e-8:return np.array([[fair_width(a,z),a] for _ in parameters])
 critical=[np.clip(v,a,b) for lo,hi,_,_ in section(float(z))[2] for v in [lo,hi]];yy=np.unique(np.r_[a,b,np.linspace(a,b,81),critical]);xx=np.array([fair_width(y,z) for y in yy]);xy=np.c_[xx,yy];length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
 return np.array([[np.interp(t*length[-1],length,xx),np.interp(t*length[-1],length,yy)] for t in parameters])
