from pathlib import Path
import copy, hashlib, json, sys
import xml.etree.ElementTree as ET
import numpy as np

WORKSPACE = Path.cwd()
HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'input_V23.na'
HISTORY = WORKSPACE / 'work/工作07_5000'
TOOLS = WORKSPACE / 'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'
sys.path.insert(0, str(TOOLS))
import native_geometry as ng


def read(path):
    tree = ET.parse(path)
    return tree, {int(part.get('instanceId')): part for part in tree.findall('ship/part')}


def geometry(part):
    return ng.mesh(part)[0]


def assign(part, vertices):
    prototype = ng.make_vertex_hull(int(part.get('instanceId')), vertices, decimals=8)
    for name in ('position','rotation','scale','vertexData'):
        part.find(name).attrib = prototype.find(name).attrib.copy()


def build():
    tree, parts = read(BASE)
    reference = next((HISTORY/'input').glob('Sch*.na'))
    _, old = read(reference)
    ship = tree.find('ship')
    groups = {g.get('name'):g for g in ship.findall('partGroups/group')}
    additions = {}
    changed = set()
    expected = []
    def add(i, sample, vectors, group):
        assert i not in parts
        p=copy.deepcopy(sample)
        p.set('instanceId', str(i))
        assign(p, vectors)
        parts[i]=p
        additions[i]=group
        ship.insert(list(ship).index(next(g for g in ship if g.tag!='part')),p)
    def update(i, verts):
        assign(parts[i], verts)
        changed.add(i)
    def link(i, j, a, b):
        expected.append((int(i),int(j),list(a),list(b)))
    # Older user-built chamfer has a single diagonal from (87.06,5.5)
    # to (97.8,7.73985). Extend the adjacent plate up to that edge.
    upper = [i for i in parts if 46500<=i<=46665]
    assert len(upper)==118 and all(geometry(parts[i])[:,1].min()>5.49999 for i in upper)
    aft=geometry(parts[1365]).copy()
    aft[[2,3]] = geometry(old[78])[[6,7]]
    update(1365,aft)
    for i,source_id in zip((41000,41001),(41,78)):
        add(i,old[source_id],geometry(old[source_id]),'实体船壳')
    link(1365,41000,[0,1],[4,5]);link(1365,41001,[2,3],[6,7]);link(41000,41001,[2,3,6,7],[0,1,4,5]);link(41000,7459,[0,1,2,3],[4,5,6,7]);link(41001,1412,[0,1,2,3],[4,5,6,7]);
    for i in upper: ship.remove(parts[i])
    # Lower shell has been manually deleted between the two red bulkheads.
    # Fit the two complete rows, sharing the long edge of the upper chamfer.
    b0=geometry(parts[40])[:4]; b1=geometry(parts[3])[:4]
    f0=geometry(parts[1417])[4:]; f1=geometry(parts[1418])[4:]
    def row(z,x,y): return np.array([[-x,y,z],[x,y,z]])
    z0=87.06; z1=102.; z2=106.
    x02=b0[1,0]+(f0[1,0]-b0[1,0])*(z1-z0)/(z2-z0)
    px0=row(z1,x02,b0[1,1]); px2=geometry(parts[41000])[:2]
    # Select the middle outboard height from the actual forward shoulder.
    px1=row(z1,geometry(old[11935])[7,0],4.28)
    mid0=np.r_[px0,px1];mid1=np.r_[px1,px2]
    for i,sample,vertices in [(41002,old[11935],np.r_[mid0,b0]),(41003,old[11944],np.r_[mid1,b1]),(41004,old[11935],np.r_[f0,mid0]),(41005,old[11944],np.r_[f1,mid1])]: add(i,sample,vertices,'实体船壳')
    link(41002,40,range(4,8),range(4));link(41003,3,range(4,8),range(4));link(41004,1417,range(4),range(4,8));link(41005,1418,range(4),range(4,8));link(41004,41002,range(4,8),range(4));link(41005,41003,range(4,8),range(4));link(41002,41003,[2,3,6,7],[0,1,4,5]);link(41004,41005,[2,3,6,7],[0,1,4,5]);link(41003,41000,[2,3,6,7],[0,1,4,5]);
    # Bring the top edge of the existing lower row onto the long bottom
    # edge, including its formerly jogged station at z=102.0.
    for ident in [11911,11912,11913,11914,11921,11922,11923,11924,11925,11926]:
        V=geometry(parts[ident]); idx=np.flatnonzero(abs(V[:,1]-b0[1,1])<.00001)
        for k in idx:
            z=V[k,2]; t=(z-b0[1,2])/(f0[1,2]-b0[1,2]);V[k,0]=np.sign(V[k,0])*((1-t)*b0[1,0]+t*f0[1,0]);
        update(ident,V)
    # Upper row forward of green patch follows the same endpoints. Retain
    # its existing break but use the same exact straight upper/lower seam.
    for i in (7459,7460):
        V=geometry(parts[i]); idx=np.flatnonzero(abs(V[:,1]-5.5)<.0001)
        for k in idx:
            z=V[k,2];V[k,0]=np.sign(V[k,0])*np.interp(z,[z1,z2],[px2[1,0],f1[3,0]])
        update(i,V)
    # Old top edge has a 10.20 cm protrusion under the aft red start.
    for i in (803,804):
        V=geometry(parts[i]); idx=np.flatnonzero((abs(V[:,2]-82.46)<.0001)&(abs(V[:,1]-3.0775)<.0001));V[idx,0]=np.sign(V[idx,0])*geometry(parts[40])[5,0]; update(i,V)
    # The exposed after ledge tapers to zero at the heel of the diagonal.
    # The red solid rises to deck level at the tip. Continue 0.25 mm into
    # its interior for a nondegenerate terminating face, below 1 mm snap.
    rear=geometry(parts[3])[[6,7]]; tip=geometry(parts[3])[[2,3]]
    y_floor=5.5
    aft_z=rear[1,2]; tip_z=tip[1,2]; hull_x=9.7695
    def endcap(lo,hi,y0,y1,z): return np.array([[lo,y0,z],[hi,y0,z],[lo,y1,z],[hi,y1,z]])
    # Keep stock 0.40 m border width at the open end, taper both pieces
    # all the way to the (concealed) closing edge of the upper shell.
    for side in (-1,1):
        rim0=rear[1,0]-.4
        for role,a0,b0,a1,b1,template,gname,number in [
            ('rim',rim0,rear[1,0],hull_x-.00015,hull_x,1353,'齐平勾边',41006),
            ('deck base',hull_x-.015,rim0,hull_x-.00045,hull_x-.00015,1350,'甲板底板',41008),
            ('deck surface',hull_x-.015,rim0,hull_x-.00045,hull_x-.00015,1351,'甲板饰面',41010)]:
            a,b=sorted((side*a0,side*b0)); c,d=sorted((side*a1,side*b1));
            if role=='rim': yrs=(5.39,5.5);yts=(5.49975,5.5)
            elif role=='deck base': yrs=(5.39,5.49);yts=(5.49975,5.49995)
            else: yrs=(5.49,5.5);yts=(5.49995,5.5)
            add(number+(side>0),parts[template],np.r_[endcap(c,d,*yts,tip_z),endcap(a,b,*yrs,aft_z)],gname)
    for gname,g in groups.items():
        ids=[int(k) for k in g.get('ids').split(',') if k]
        ids=[k for k in ids if k not in upper]+[k for k,group in additions.items() if group==gname]
        g.set('ids',','.join(map(str,ids)))
    dest=HERE/'bow.na'
    ET.indent(tree,space='  ')
    dest.write_bytes(ET.tostring(tree.getroot(),encoding='utf-8')+bytes([10]))
    report={'baseline_sha256':hashlib.sha256(BASE.read_bytes()).hexdigest(),'historical_handbuilt_source':str(reference),'removed':upper,'added':additions,'changed':sorted(changed),'direct_vertex_seams':expected,'protected_red':[3,40,1417,1418]}
    (HERE/'bow_manifest.json').write_text(json.dumps(report,indent=1,ensure_ascii=False),encoding='utf8')
    return dest

if __name__=='__main__': print(build())

