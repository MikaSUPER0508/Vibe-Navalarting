from pathlib import Path
import sys, xml.etree.ElementTree as ET, json, copy
import numpy as np

w=Path(__file__).resolve().parent
sys.path[:0]=['work/schlieffen_v4','NavalArt_Agent_Kit/navalart-native-shipwright/scripts']
from sections import cut, crossings
from native_geometry import mesh, make_vertex_hull, volume

source=ET.parse(next((w/'input').glob('Sch*.na')))
ship=source.find('ship'); groups=ship.find('partGroups')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
base={i:mesh(p)[0] for i,p in parts.items() if p.get('id')=='701'}
source_mesh=np.load('work/schlieffen_v10_fair_hull/source_hull.npz')['bow_1_0.0']

def xyz(i,verts):
    p=parts[i]; new=make_vertex_hull(i,verts,decimals=7)
    for tag in ('position','rotation','scale','vertexData'):
        p.find(tag).attrib=new.find(tag).attrib.copy()

def move(i,test,target):
    vertices=mesh(parts[i])[0].copy()
    for coord in vertices:
        if test(coord):coord[0]=np.sign(coord[0])*target
    xyz(i,vertices)

left,right=87.06,102.
stations=np.array([left,90.13,91.66,92.43,94.73,97.8,99.2,100.6,right]);y0=3.0775
# Real lower seam of the V21 pieces. The split at the middle of the diagonal is its measured corner.
water=[11911,11912,11913,11914,11921,11922,11923]
actual={round(z,5):x for i in water for x,y,z in base[i] if x>0 and abs(y-y0)<.001}
def interpolate(rows,z):return np.interp(z,sorted(rows),[rows[k] for k in sorted(rows)])
def sample(z,y):return max(crossings(cut(source_mesh,2,z),1,[y],0)[0])

move(1359,lambda v:abs(v[2]-left)<.0001 and abs(v[1]-y0)<.0001,actual[left])
move(11923,lambda v:abs(v[2]-right)<.0001 and abs(v[1]-y0)<.0001,base[11935][5,0]);actual[right]=base[11935][5,0]

# The existing hand-edited outer side is an actual triangulated surface with a hard diagonal.
# Each constant-Z slice retains both its source triangle edge and its two end faces.
from shapely.geometry import LineString
oldside=np.concatenate([base[i][[[1,5,3],[3,5,7]]] for i in (41,75,76,78)])
anchors=np.array([[base[41][5,2],base[41][5,1]],[base[41][7,2],base[41][7,1]],[base[75][3,2],base[75][3,1]]]);anchors=anchors[np.argsort(anchors[:,0])]
def native(z,y):
    if z==left:return base[41][5,0]
    if z==right:return np.interp(y,base[41][[1,3],1].tolist()+[base[78][3,1]],base[41][[1,3],0].tolist()+[base[78][3,0]])
    ys=crossings(cut(oldside,2,z),1,[y],0)[0]
    if len(ys):return max(ys)
    seg=cut(oldside,2,z).reshape(-1,3);return seg[np.argmin(abs(seg[:,1]-y)),0]

# Align the lower bands, its narrow weather-deck ledge and the upper shell at common longitudinal stations.
def cross(z):
    raw=sample(z,4.28);x1=base[1360][1,0] if z==left else base[11944][5,0] if z==right else raw
    x2=base[1360][3,0] if z==left else base[11947][5,0] if z==right else sample(z,5.39)
    top_y=base[75][7,1]+(z-left)/(97.8-left)*(base[75][3,1]-base[75][7,1]) if z<=97.8 else np.interp(z,[97.8,right],[base[75][3,1],base[78][3,1]])
    upperbottom=native(z,5.5);xh=base[1364][3,0] if z==left else max(upperbottom,sample(z,5.4999)) if z<90.13 else upperbottom
    if z==right:xh=base[41][1,0]
    low=[[interpolate(actual,z),y0],[x1,4.28],[x2,5.39],[xh,5.5]]
    mid=np.interp(z,anchors[:,0],anchors[:,1]) if z<=97.8 else np.interp(z,[97.8,right],[anchors[-1,1],base[78][1,1]])
    # At each hard corner split the two neighboring triangular regions into full quadrilaterals.
    h1=5.5+(mid-5.5)*.5;h2=mid+(top_y-mid)*.5
    heights=[5.5,h1,mid,h2,top_y]
    return low,[[native(z,h),h] for h in heights]

rows=[cross(z) for z in stations];added=[];meta=[]
def end(z,a,b):return np.array([[-a[0],a[1],z],[a[0],a[1],z],[-b[0],b[1],z],[b[0],b[1],z]])
def emit(v,role,template):
    i=46000+len(added);p=copy.deepcopy(parts[template]);p.set('instanceId',str(i));parts[i]=p;xyz(i,v);ship.insert(list(ship).index(groups),p);added.append(i);meta.append((i,role));return i

lower_ids=[]; upper_ids=[]
for j,(a,b) in enumerate(zip(stations,stations[1:])):
    for level in range(3):
        x,y=rows[j][0],rows[j+1][0];v=np.r_[end(b,y[level],y[level+1]),end(a,x[level],x[level+1])];lower_ids.append(emit(v,'lower',11947 if level==2 else 11935))
    # Partition into two half-width pieces on the flat side only when a cross-section collapses at the crease endpoint.
    # A constant-height auxiliary row on either side gives the original diagonal a quadrilateral endpoint.
    x,y=rows[j][1],rows[j+1][1]
    for k in range(4):
        f=end(b,y[k],y[k+1]);r=end(a,x[k],x[k+1]);v=np.r_[f,r]
        if min(np.linalg.norm(f[2]-f[0]),np.linalg.norm(r[2]-r[0]))<1e-6:
            # Three distinct side-profile vertices: tile into three convex quads using edge midpoints and centroid.
            ring=np.array([r[1],f[1],f[3],r[3]]); q=[]
            for pt in ring:
                if not any(np.linalg.norm(pt-t)<1e-6 for t in q):q.append(pt)
            if len(q)!=3:raise ValueError((j,k,q))
            q=np.array(q);common=q.mean(0);m=(q+np.roll(q,-1,axis=0))/2
            for l in range(3):
                edges=np.array([q[l],m[l],common,m[l-1]]);u=edges[[0,1,3,2]];vv=np.r_[u,u*[-1,1,1]]
                from orientation import orient
                upper_ids.append(emit(vv[orient(vv)],'upper hard crease',41))
        else:upper_ids.append(emit(v,'upper hard crease',41))

for i in (41,75,76,78):ship.remove(parts[i]);
for group in groups.findall('group'):
    ids=[i for i in group.get('ids','').split(',') if i and int(i) not in (41,75,76,78)]
    if group.get('name')=='实体船壳':ids.extend(map(str,added))
    group.set('ids',','.join(ids))
out=w/'bow_backup';out.mkdir(exist_ok=True);ET.indent(source,space='  ');(out/'candidate.na').write_bytes(ET.tostring(source.getroot(),encoding='utf-8').replace(b'\n',b'\r\n')+b'\r\n');(out/'rows.json').write_text(json.dumps({'stations':stations.tolist(),'rows':rows,'added':meta}),encoding='utf8')
print(len(added),len(ship.findall('part')))
