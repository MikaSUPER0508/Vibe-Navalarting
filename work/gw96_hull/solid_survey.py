from collections import defaultdict, Counter
from build import np, SOURCE, fan, load_obj, normals, outward_faces, unit
from scipy.optimize import linprog

V, OBJ = load_obj(SOURCE)
V = np.array(V)
POLYS, INCIDENCE = outward_faces(V, OBJ)
TRIANGLES = V[fan(POLYS)]
NORMALS = unit(normals(TRIANGLES))


def kernel(lo,hi):
    active = (TRIANGLES[:,:,2].min(1)<hi) & (TRIANGLES[:,:,2].max(1)>lo)
    n = NORMALS[active]
    support = np.sum(n*TRIANGLES[active,0],axis=1)
    res = linprog([0,0,0,-1],A_ub=np.c_[n,np.ones(len(n))], b_ub=support,
                  bounds=[(0,0),(None,None),(lo,hi),(None,None)],method='highs')
    return res.x.round(5).tolist()


if __name__=='__main__':
    bounds = [(min(a),max(a)) for a in V.T]
    print(bounds)
    qs = [(int(i),float(ang),TRIANGLES[i].mean(0).round(3).tolist()) for i,ang in enumerate(NORMALS[:,1]) if ang<-.99 and TRIANGLES[i,:,1].mean()>1]
    print('downward surfaces above y=1', qs[:60])
    edges = [e for e,n in INCIDENCE.items() if len(n)==1]
    graph = defaultdict(list)
    for a,b in edges:
        graph[a].append(b)
        graph[b].append(a)
    seen=set()
    for i in graph:
        if i in seen:continue
        chain=[i]; seen.add(i)
        while len(c:=[j for j in graph[chain[-1]] if j not in seen]):
            chain.append(c[0]);seen.add(c[0])
        print('open loop', len(chain), 'xyz:',V[chain].round(3).tolist())
    for a,b in [(-104,107),(-69,107),(-69,96),(-65,107),(-104,-70),(-104,-83),(-83,-70),(-71,-65),(-65,80),(80,107),(-104,-65),(-104,-68),(-101,-70),(-74,-65)]:
        print('kernel',a,b,kernel(a,b))
