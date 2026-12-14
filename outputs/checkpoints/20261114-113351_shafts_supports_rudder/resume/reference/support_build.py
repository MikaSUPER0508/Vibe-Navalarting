from pathlib import Path
import sys,json,hashlib,math,collections,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;W=D.parent;sys.path.insert(0,str(W));import native_geometry as G
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
src=json.loads((D/'support_source_sections.json').read_text('utf-8'));tree=E.parse(W/'input.na');old={int(e.get('instanceId')):e for e in tree.findall('./ship/part')}
groups=tree.findall('./ship/partGroups/group');hullids={int(i) for g in groups if g.get('name') in ['Hull structure','Waterline'] for i in g.get('ids').split(',')}
tri=[];owner=[]
for i,e in old.items():
 if i not in hullids:continue
 m=G.mesh(e)
 if m is None:continue
 v,f=m
 if v[:,2].max()<-140 or v[:,2].min()>-90 or v[:,1].min()>-2:continue
 tri.extend(v[f]);owner.extend([i]*len(f))
T=np.array(tri);owner=np.array(owner);e1=T[:,1]-T[:,0];e2=T[:,2]-T[:,0]
def ray(o,d):
 h=np.cross(d,e2);a=np.einsum('ij,ij->i',e1,h);good=abs(a)>1e-10;inv=np.divide(1,a,out=np.zeros_like(a),where=good);s=o-T[:,0];u=inv*np.einsum('ij,ij->i',s,h);q=np.cross(s,e1);v=inv*(q@d);dist=inv*np.einsum('ij,ij->i',e2,q);good&=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)&(dist>1e-6)
 inds=np.where(good)[0]
 if not len(inds):return None
 i=inds[np.argmin(dist[inds])];return float(dist[i]),int(owner[i])
def fmt(x):return f'{float(x):.5f}'.rstrip('0').rstrip('.') if abs(x)>=.000005 else '0'
def euler(matrix):
 x=math.asin(np.clip(-matrix[1,2],-1,1));y=math.atan2(matrix[0,2],matrix[2,2]);z=math.atan2(matrix[1,0],matrix[1,1])
 return [float(np.degrees(q)%360) for q in [x,y,z]]
def element(i,start,end,wstart,wend,height,chord,normal,color):
 span=(end-start)/np.linalg.norm(end-start);R=np.column_stack([chord,normal,span]);assert abs(np.linalg.det(R)-1)<1e-8
 e=E.Element('part',id='0',instanceId=str(i));E.SubElement(e,'data',length=fmt(np.linalg.norm(end-start)),height=fmt(height),frontWidth=fmt(wend),backWidth=fmt(wstart),frontSpread='0',backSpread='0',upCurve='1',downCurve='1',heightScale='1',heightOffset='0')
 E.SubElement(e,'position',**{k:fmt(v) for k,v in zip('xyz',(start+end)/2)})
 E.SubElement(e,'rotation',**{k:fmt(v) for k,v in zip('xyz',euler(R))});E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=color,gloss='30');E.SubElement(e,'armor',value='20')
 m=G.mesh(e);assert G.volume(*m)>0;return e
shaft_tree=E.parse(W/'candidate.na');build=json.loads((W/'build_report.json').read_text('utf-8'));shaft_parts={int(e.get('instanceId')):e for e in shaft_tree.findall('./ship/part') if int(e.get('instanceId')) not in old}
def inside_convex(e,points):
 v,f=G.mesh(e);ts=v[f];n=np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0]);length=np.linalg.norm(n,axis=1);valid=length>1e-10;n=n[valid]/length[valid,None];t=ts[valid,0];center=v.mean(0);flip=np.einsum('ij,ij->i',center-t,n)>0;n[flip]*=-1
 return np.max(points@n.T-np.einsum('ij,ij->i',t,n)[None,:],axis=1)
root=E.Element('supportAdditions');metadata=[];instance=800000
for a in src:
 family,leg=a['family'],a['leg'];span=np.array(a['span_direction']);chord=np.array(a['chord_direction']);normal=np.array(a['thickness_direction']);collar=np.array(a['collar_center'])
 center_sections=[x for x in a['sections'] if .9<x['t']<2.5]
 noff=float(np.median([x['normal_offset'] for x in center_sections]));uoff=float(np.median([x['chord_offset'] for x in center_sections]));collar=collar+normal*noff+chord*uoff
 # Source struts use flared attachment ends and a narrow constant mid-web.
 wmid=float(np.median([x['width'] for x in center_sections]));thickness=float(np.median([x['thickness'] for x in center_sections]));thickness=round(thickness,3)
 wshaft=max(x['width'] for x in a['sections'][:5]);wroot=max(x['width'] for x in a['sections'][-6:])
 # The root ellipse cap must be hidden inside the actual current hull on
 # BOTH sides. Query every corresponding end-ring point before sizing span.
 roots=[];contacts={}
 for side in [-1,1]:
  M=np.array([side,1,1]);cc=collar*M;ss=span*M;uu=chord*M;nn=normal*M
  hits=[]
  for j in range(24):
   theta=j*math.pi/12;offset=uu*math.sin(theta)*wroot/2+nn*math.cos(theta)*thickness/2
   h=ray(cc+offset,ss);assert h is not None,(family,leg,side,j)
   hits.append(dict(ring_vertex=j,distance=h[0],part=h[1],color=old[h[1]].find('color').get('hex')))
  roots.extend(x['distance'] for x in hits);contacts[side]=hits
 length=max(roots)+.08;join=.5*length;overlap=.015
 for side in [-1,1]:
  M=np.array([side,1,1]);cc=collar*M;ss=span*M;uu=chord*M
  # Choose Y-axis to preserve a right-handed frame after mirroring X.
  nn=np.cross(ss,uu);nn/=np.linalg.norm(nn)
  color=collections.Counter(x['color'] for x in contacts[side]).most_common(1)[0][0]
  assert color in ['4D2826','703A37','4E3030'],(family,leg,color)
  endpoints=[(cc,cc+ss*(join+overlap/2),wshaft,wmid),(cc+ss*(join-overlap/2),cc+ss*length,wmid,wroot)]
  ids=[];elements=[]
  for start,end,ws,we in endpoints:
   e=element(instance,start,end,ws,we,thickness,uu,nn,color);root.append(e);ids.append(instance);elements.append(e);instance+=1
  # Actual serialized first cap must lie within a bearing sleeve, not merely
  # touch an ideal centerline. The source sleeve selected for each axis is
  # long enough that this whole elliptical base is hidden.
  assembly=next(x for x in build['assemblies'] if x['family']==family and x['side']==side)
  sleeves=[shaft_parts[i] for i in assembly['ids'][1:4]]
  vv,ff=G.mesh(elements[0]);base=vv[24:48];dist=np.column_stack([inside_convex(e,base) for e in sleeves]);maxoutside=float(dist.min(1).max())
  assert maxoutside<0.001,(family,leg,side,maxoutside)
  # Check the serialized root cap end actually remains beyond its first
  # actual shell hit after rounding all new values to five decimals.
  vv2,ff2=G.mesh(elements[1]);cap=vv2[:24];margins=[];hitids=[]
  for q in cap:
   # Reconstruct each cap ray back at the leg's axial origin.
   along=float((q-cc)@ss);origin=q-ss*along;h=ray(origin,ss);assert h is not None
   margins.append(along-h[0]);hitids.append(h[1])
  assert min(margins)>.075,(family,leg,side,min(margins))
  metadata.append(dict(family=family,leg=leg,side=side,ids=ids,source_group=a['group'],source_component=a['component'],source_chord_center_offset_m=uoff,source_normal_center_offset_m=noff,shaft_attachment_center=cc.tolist(),hull_attachment_center=(cc+ss*length).tolist(),span_direction=ss.tolist(),chord_direction=uu.tolist(),length_m=length,width_at_sleeve_m=wshaft,width_at_waist_m=wmid,width_at_hull_m=wroot,thickness_m=thickness,color=color,gloss=30,middle_span_overlap_m=overlap,actual_sleeve_maximum_base_cap_outside_distance_m=maxoutside,actual_hull_minimum_root_cap_embedding_m=min(margins),actual_hull_maximum_root_cap_embedding_m=max(margins),actual_hull_contact_parts=sorted(set(hitids)),actual_hull_contact_rays=contacts[side]))
E.indent(root,space='  ');E.ElementTree(root).write(D/'support_additions.xml',encoding='utf-8',xml_declaration=True)
out=dict(passed=True,input_sha256=sha(W/'input.na'),shaft_candidate_sha256=sha(W/'candidate.na'),source_obj_sha256='a121daeeae604aff1d8fd8404c991bd5274044a2ad1c1ef7cab985afddf02129',source_scale=15,added_native0=16,total_shaft_and_support_additions=36,temporary_instance_ids=True,no_existing_parts_modified=True,legs=metadata)
(D/'support_metadata.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps({k:v for k,v in out.items() if k!='legs'},indent=2))
for x in metadata:print(x['family'],x['leg'],x['side'],x['ids'],'length',x['length_m'],'embed',x['actual_hull_minimum_root_cap_embedding_m'],'parts',x['actual_hull_contact_parts'])
