from pathlib import Path
import sys,json,math,hashlib,xml.etree.ElementTree as E,numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
folder=D/'五角星_原生5件';folder.mkdir(exist_ok=True);name=folder.name;R=1/(1+math.cos(math.pi/5));r=R*(3-math.sqrt(5))/2;outer=np.array([[R*math.cos(math.pi/2+k*2*math.pi/5),R*math.sin(math.pi/2+k*2*math.pi/5)] for k in range(5)]);inner=np.array([[r*math.cos(math.pi/2+(k+.5)*2*math.pi/5),r*math.sin(math.pi/2+(k+.5)*2*math.pi/5)] for k in range(5)]);allv=[];polys=[];meshes=[]
for k in range(5):
 q=np.array([[0.,0.],inner[(k-1)%5],outer[k],inner[k]]);front=np.c_[q,np.full(4,.02)];back=front.copy();back[:,2]=-.02;v=np.array([front[0],back[0],front[1],back[1],front[3],back[3],front[2],back[2]])
 if N.volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 v=np.round(v,7);assert N.volume(v)>0;meshes.append(v);allv.extend(v);polys.append(Polygon(q))
allv=np.array(allv);lo,hi=allv.min(0),allv.max(0);root=E.Element('root');cp=E.SubElement(root,'customPart',author='NavalArt',description='五角星；高1米，厚0.04米，可整体缩放和旋转。',Parts='5',**{f'Size{a.upper()}':format(hi[k]-lo[k],'.9g') for k,a in enumerate('xyz')},**{f'Center{a.upper()}':format((hi[k]+lo[k])/2,'.9g') for k,a in enumerate('xyz')})
for k,v in enumerate(meshes,1):
 e=E.SubElement(cp,'part',id='701',instanceId=str(k),ignorePhysics='true');E.SubElement(e,'vertexData',**{pre+a:format(float(v[j,t]),'.9g') for j,pre in enumerate(N.PRE) for t,a in enumerate('xyz')},sym='None');E.SubElement(e,'position',x='0',y='0',z='0');E.SubElement(e,'rotation',x='0',y='0',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex='FF0000',gloss='0');E.SubElement(e,'armor',value='5')
E.indent(root,space='  ');path=folder/(name+'.napart');E.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True);union=unary_union(polys);assert union.geom_type=='Polygon' and len(union.interiors)==0 and abs(sum(p.area for p in polys)-union.area)<1e-12
report=dict(parts=5,height_m=float(hi[1]-lo[1]),width_m=float(hi[0]-lo[0]),thickness_m=float(hi[2]-lo[2]),color='FF0000',native_701=True,projection_area=union.area,volume=sum(N.volume(v) for v in meshes),closed_star_outline=True,file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),game_runtime_test=False);(D/'star_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps(report,ensure_ascii=True,indent=2))
