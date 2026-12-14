from pathlib import Path
import copy,json,hashlib,re,xml.etree.ElementTree as ET
import numpy as np
F=np.array([[0,1,2],[2,1,3],[5,4,6],[6,7,5],[1,7,3],[7,1,5],[4,0,6],[6,0,2],[1,0,5],[5,0,4],[7,2,3],[7,6,2]])
PRE=['a','b','c','d','i','ii','iii','iv']
def volume(v):
 t=(v-v.mean(0))[F];return float(np.einsum('ij,ij->i',t[:,0],np.cross(t[:,1],t[:,2])).sum()/6)
def read701(e):
 d=e.find('vertexData');c=np.array([float(e.find('position').get(a)) for a in 'xyz']);s=np.array([float(e.find('scale').get(a)) for a in 'xyz'])
 assert max(abs(float(e.find('rotation').get(a))) for a in 'xyz')<1e-7
 return np.array([[float(d.get(k+a)) for a in 'xyz'] for k in PRE])*s+c
def fmt(x):return f'{float(x):.5f}'.rstrip('0').rstrip('.') if abs(float(x))>=.000005 else '0'
def rounded(e):
 e=copy.deepcopy(e)
 for n in e.iter():
  if n.tag in ['position','rotation','scale','vertexData','data','armor']:
   for k,x in list(n.attrib.items()):
    try:n.set(k,fmt(float(x)))
    except ValueError:pass
  elif n.tag=='color' and 'gloss' in n.attrib:n.set('gloss',fmt(n.get('gloss')))
 return e
def element(p,i):
 v=np.round(np.array(p['v'],float),5)
 if volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 assert volume(v)>1e-10,(p['label'],volume(v))
 c=np.round(v.mean(0),5);local=np.round(v-c,5)
 e=ET.Element('part',id='701',instanceId=str(i))
 if not p.get('physics',False):e.set('ignorePhysics','true')
 ET.SubElement(e,'vertexData',**{k+a:fmt(local[j,t]) for j,k in enumerate(PRE) for t,a in enumerate('xyz')},sym='None')
 ET.SubElement(e,'position',**{a:fmt(c[t]) for t,a in enumerate('xyz')})
 ET.SubElement(e,'rotation',x='0',y='0',z='0');ET.SubElement(e,'scale',x='1',y='1',z='1')
 ET.SubElement(e,'color',hex=p['color'],gloss=fmt(p.get('gloss',0)),**({'deckType':'Wooden'} if p.get('deckType')=='Wooden' else {}))
 ET.SubElement(e,'armor',value=fmt(p.get('armor',32 if p.get('physics') else 5)))
 return e
def export(basefile,baseparts,parts,path,description,group_fn=None):
 root=ET.parse(basefile).getroot();ship=root.find('ship');old={int(e.get('instanceId')):e for e in ship.findall('part')};oldgroups=copy.deepcopy(ship.find('partGroups'));membership={int(i):g.get('name') for g in oldgroups for i in g.get('ids').split(',')}
 for e in list(ship):ship.remove(e)
 groups={};result=[]
 for i,p in enumerate(parts,1):
  p=copy.deepcopy(p);sid=p.pop('instanceId',None)
  if p.pop('_rewrite',False) or sid is None:e=element(p,i)
  else:e=rounded(old[sid]);e.set('instanceId',str(i))
  if sid is not None:p['original_instanceId']=sid
  p['instanceId']=i
  if e.get('id')=='701':p['v']=read701(e).tolist();p['faces']=F.tolist();p['id']=701
  name=group_fn(p) if group_fn else membership.get(sid,p.get('v8_group','Hull optimized'))
  groups.setdefault(name,[]).append(i);ship.append(e);result.append(p)
 pg=ET.SubElement(ship,'partGroups')
 assert len(groups)<=10,(len(groups),groups.keys())
 for j,(name,ids) in enumerate(groups.items()):ET.SubElement(pg,'group',name=name,hotkey=str(j),primary=str(ids[0]),ids=','.join(map(str,ids)))
 ship.set('description',description);ship.set('alwaysgeneratenewthumbnail','True');ET.indent(root,space='  ')
 Path(path).parent.mkdir(parents=True,exist_ok=True);ET.ElementTree(root).write(path,encoding='utf-8')
 return result
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def validate(path):
 root=ET.parse(path).getroot();parts=root.findall('./ship/part');ids=[int(e.get('instanceId')) for e in parts];assert len(set(ids))==len(ids)
 decimals=0;minimum=float('inf')
 for e in parts:
  assert e.get('id') in ['0','701']
  for n in e:
   if n.tag not in ['position','rotation','scale','vertexData','data','armor','color']:continue
   for k,x in n.attrib.items():
    if n.tag=='color' and k!='gloss':continue
    try:f=float(x)
    except ValueError:continue
    assert np.isfinite(f)
    assert abs(f-round(f,5))<1e-10,(e.get('instanceId'),n.tag,k,x)
    if '.' in x:decimals=max(decimals,len(x.split('.')[-1]))
  if e.get('id')=='701':
   vol=volume(read701(e));assert vol>0,(e.get('instanceId'),vol);minimum=min(minimum,vol)
 groups=root.findall('./ship/partGroups/group');groupids=[int(i) for g in groups for i in g.get('ids').split(',')]
 assert sorted(groupids)==sorted(ids) and len(groups)<=10
 return dict(passed=True,parts=len(parts),maximum_decimal_places=decimals,minimum_native701_volume=minimum,groups=len(groups),sha256=digest(path),game_runtime_test=False)
