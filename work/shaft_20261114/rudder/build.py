from pathlib import Path
import sys,json,math,hashlib,xml.etree.ElementTree as E
import numpy as np
sys.path.insert(0,str(Path(__file__).parent.parent));from native_geometry import mesh,volume
D=Path(__file__).parent
source=json.loads((D/'inspection.json').read_text('utf-8'))['source'][0]
sv=np.array(source['v']);st=sv[np.array(source['f'])]
def halfwidth(y,z):
 p=np.array([y,z]);a=st[:,0,1:];b=st[:,1,1:];c=st[:,2,1:];v0=b-a;v1=c-a;v2=p-a
 det=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0];good=abs(det)>1e-10
 u=np.divide(v2[:,0]*v1[:,1]-v2[:,1]*v1[:,0],det,out=np.zeros_like(det),where=good)
 v=np.divide(v0[:,0]*v2[:,1]-v0[:,1]*v2[:,0],det,out=np.zeros_like(det),where=good)
 good&=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)
 xs=st[:,0,0]+u*(st[:,1,0]-st[:,0,0])+v*(st[:,2,0]-st[:,0,0])
 return max(.02,float(abs(xs[good]).max())) if good.any() else .02
def node(z,lo,hi):return dict(z=z,lo=lo,hi=hi,wl=halfwidth(lo,z),wh=halfwidth(hi,z))
# Shared nodes follow the actual source Y/Z outline. A 44mm flattening of the
# top near the aft corner makes the native clipped-height rings nest cleanly.
rear=[node(-134.7195,-4.3885,-4.3685),node(-134.4435,-5.93833536585,-3.9225),node(-133.7115,-9.624,-3.86954024768),node(-132.513,-10.5915,-3.86954024768),node(-130.0995,-10.5915,-4.54237376238)]
rear[0]['wl']=rear[0]['wh']=.039
branch=rear[-1]
def subnode(z,lo,hi):
 n=node(z,lo,hi)
 if abs(z-branch['z'])<1e-8:
  slope=(branch['wh']-branch['wl'])/(branch['hi']-branch['lo'])
  n['wl']=branch['wl']+slope*(lo-branch['lo']);n['wh']=branch['wl']+slope*(hi-branch['lo'])
 return n
upper=[subnode(-130.0995,-7.2105,-4.54237376238),node(-128.8275,-7.2105,-4.6485)]
lower=[subnode(-130.0995,-10.5915,-7.941),node(-128.8275,-10.5915,-7.941),node(-127.059,-10.5915,-7.1295),node(-126.0045,-10.5915,-7.0155),node(-125.5725,-10.2795,-7.2555)]
lower[-1]['wl']=lower[-1]['wh']=.02
def fmt(x):
 s=f'{float(x):.5f}'.rstrip('0').rstrip('.');return s if s not in ['','-0'] else '0'
root=E.Element('parts');metadata=[]
def add_segment(a,b,label):
 idx=900000+len(metadata)
 if b['hi']-b['lo']>a['hi']-a['lo']:a,b=b,a
 H=a['hi']-a['lo'];hf=b['hi']-b['lo'];cy=(a['hi']+a['lo'])/2;cf=(b['hi']+b['lo'])/2
 assert b['lo']>=a['lo']-1e-7 and b['hi']<=a['hi']+1e-7,(label,a,b)
 e=E.SubElement(root,'part',id='0',instanceId=str(idx))
 E.SubElement(e,'data',length=fmt(abs(b['z']-a['z'])),height=fmt(H),frontWidth=fmt(2*b['wl']),backWidth=fmt(2*a['wl']),frontSpread=fmt(2*(b['wh']-b['wl'])),backSpread=fmt(2*(a['wh']-a['wl'])),upCurve='0',downCurve='0',heightScale=fmt(hf/H),heightOffset=fmt((cf-cy)/H))
 E.SubElement(e,'position',x='0',y=fmt(cy),z=fmt((a['z']+b['z'])/2));E.SubElement(e,'rotation',x='0',y='0' if b['z']>a['z'] else '180',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex='4D2826',gloss='30');E.SubElement(e,'armor',value='30')
 vv,ff=mesh(e);assert volume(vv,ff)>0
 metadata.append(dict(instanceId=idx,label=label,back=a,front=b,volume_m3=volume(vv,ff)))
for j,(a,b) in enumerate(zip(rear,rear[1:])):add_segment(a,b,f'aft blade loft {j+1}')
add_segment(upper[0],upper[1],'upper balance notch cheek')
for j,(a,b) in enumerate(zip(lower,lower[1:])):add_segment(a,b,f'lower balance blade loft {j+1}')
# Source 63/component32 is a vertical circular stock. It passes through the
# preserved blade notch cheek and extends to the fixed hull at the source top.
idx=900000+len(metadata);e=E.SubElement(root,'part',id='0',instanceId=str(idx))
E.SubElement(e,'data',length='4.295',height='0.738',frontWidth='0.738',backWidth='0.738',frontSpread='0',backSpread='0',upCurve='1',downCurve='1',heightScale='1',heightOffset='0')
E.SubElement(e,'position',x='0',y='-5.9725',z='-129.3285');E.SubElement(e,'rotation',x='270',y='0',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex='4D2826',gloss='30');E.SubElement(e,'armor',value='30')
vv,ff=mesh(e);metadata.append(dict(instanceId=idx,label='vertical rudder stock',source_component=32,volume_m3=volume(vv,ff)))
assert len(root)==10
E.indent(root,space='  ');E.ElementTree(root).write(D/'additions.xml',encoding='utf-8',xml_declaration=True)
(D/'removed_ids.json').write_text(json.dumps([170,171,172,173,174]),'utf-8')
(D/'metadata.json').write_text(json.dumps(dict(count=len(root),parts=metadata,source_group=63,source_blade_component=8,source_stock_component=32,source_scale=15,source_obj_sha256='a121daeeae604aff1d8fd8404c991bd5274044a2ad1c1ef7cab985afddf02129',approximation='9 native0 trapezoidal lofts with exact shared intervals; source leading balance notch retained; 1 native0 circular stock',top_corner_softening_m=.04432),indent=2),'utf-8')
print('ADDED',len(root),'SHA256',hashlib.sha256((D/'additions.xml').read_bytes()).hexdigest())
