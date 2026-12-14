import sys
from pathlib import Path;sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from supervisor_check import *
import itertools
sys.path.insert(0,'work/schlieffen_v4');from sections import cut,crossings

def inspect_bow(path):
    ps=parts(path);j=json.loads((w/'hull/rows.json').read_text());stations=np.array(j['stations']); source=np.load('work/schlieffen_v10_fair_hull/source_hull.npz')['bow_1_0.0'];solids={i:mesh(ps[i])[0] for i,label in j['added']};old=np.concatenate([tr(orig[i]) for i in (41,75,76,78)]);new=np.concatenate([v[F] for v in solids.values()]);
    delta=[]; source_err=[];joins=[]; nodal=[]; stats={}
    for z in np.linspace(stations[0]+.005,stations[-1]-.005,63):
        so=cut(source,2,z);oo=cut(old,2,z);nn=cut(new,2,z)
        for y in np.arange(5.509,7.52,.091):
            left=crossings(oo,1,[y],0)[0];right=crossings(nn,1,[y],0)[0]
            if len(left) and len(right):
                delta.extend([abs(left.max()-right.max()),abs(left.min()-right.min())]);
        for y in [4.28,5.39]:
            left=crossings(so,1,[y],0)[0];right=crossings(nn,1,[y],0)[0]
            if len(left) and len(right):source_err.extend([abs(left.max()-right.max()),abs(left.min()-right.min())]);
    for z in stations[1:-1]:
        left=[v for v in solids.values() if v[:,2].min()<z-.000001 and abs(v[:,2].max()-z)<.000001];right=[v for v in solids.values() if v[:,2].max()>z+.000001 and abs(v[:,2].min()-z)<.000001]; a=np.concatenate([v[np.abs(v[:,2]-z)<.000001] for v in left]);b=np.concatenate([v[np.abs(v[:,2]-z)<.000001] for v in right]);
        a=np.unique(a.round(7),axis=0);b=np.unique(b.round(7),axis=0);d=np.linalg.norm(a[:,None]-b[None,:],axis=2); nodal.append([round(z,3),round(float(d.min(0).max()),7),round(float(d.min(1).max()),7)])
        # The adjacent filled end polygons lie in the same z plane. Using their union accounts for T-junctions.
        def cross_section(solids):return unary_union([MultiPoint(v[abs(v[:,2]-z)<.000001,:2]).convex_hull for v in solids]);
        A=cross_section(left);B=cross_section(right);joins.append([round(z,3),round(A.symmetric_difference(B).area,7),round(A.hausdorff_distance(B),7)]);
    return {'count':len(solids),'upper_v21_crease':{'samples':len(delta),'max_m':float(max(delta)),'p95_m':float(np.quantile(delta,.95))},'lower_obj_station_stripes':{'samples':len(source_err),'max_m':float(max(source_err)),'p95_m':float(np.quantile(source_err,.95))},'station_interfaces_area_hausdorff':joins,'station_vertex_mismatch_directed':nodal}

if __name__=='__main__':print(json.dumps(inspect_bow(Path(sys.argv[1])),indent=2))
