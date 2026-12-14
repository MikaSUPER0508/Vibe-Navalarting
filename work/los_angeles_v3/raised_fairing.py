from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
V2_WORK = HERE.parent/'los_angeles_v2'
sys.path.insert(0,str(V2_WORK))
from build_v2 import Source, Ship, F, mesh, volume, section, crossing, digest
from verify_v2 import decode, jacobians

OUT = HERE.parents[1]/'outputs'/'Los_Angeles_I_V3'
BASE = OUT.parent/'Los_Angeles_I_V2'/'Los_Angeles_I_V2.na'
REFLECTION = np.array([-1,1,1])


class HullSurface:
    def __init__(self, parts):
        vertices = np.array([decode(p) for p in parts])
        self.tris = vertices[:,F].reshape(-1,3,3)
        self.zmin = self.tris[:,:,2].min(axis=1)
        self.zmax = self.tris[:,:,2].max(axis=1)

    @lru_cache(None)
    def profile(self,z):
        choices = []
        for q in (z,z-0.000006,z+0.000006):
            active = self.tris[(self.zmin<q)&(self.zmax>=q)]
            if len(active):
                choices.append(section(active,2,q,(0,1)))
        return np.concatenate(choices)

    def roof(self,z,x):
        hits = crossing(self.profile(float(z)),0,x)
        if not len(hits):
            raise ValueError(f'No base hull under contact point x={x:.6f}, z={z:.6f}')
        return float(hits.max())


class Fairing:
    def __init__(self,triangles,hull,breadth,max_intervals):
        self.tri = triangles*REFLECTION
        self.hull = hull
        self.u = np.array(breadth)
        zmin,zmax = self.tri[:,:,2].min(),self.tri[:,:,2].max()
        self.limits = (float(zmin),float(zmax))
        candidates = np.unique(np.r_[np.linspace(zmin,zmax,420),self.tri[:,:,2].ravel(),
                            zmin+.035,zmin+.09,zmin+.19,zmax-.19,zmax-.09,zmax-.035])
        candidates = candidates[(candidates>=zmin)&(candidates<=zmax)]
        self.z = self.select(candidates,max_intervals)

    @lru_cache(None)
    def source_outline(self,z):
        lo,hi = self.limits
        q = float(np.clip(z,lo+.00012,hi-.00012))
        return section(self.tri,2,q,(0,1))

    def section_points(self,z,u):
        seg = self.source_outline(float(z))
        xy = seg.reshape(-1,2)
        lo,hi = float(xy[:,0].min()),float(xy[:,0].max())
        if hi-lo<.012:
            center=(lo+hi)/2
            lo,hi=center-.006,center+.006
        x = lo+(hi-lo)*np.asarray(u)
        y = []
        for q in x:
            hits = crossing(seg,0,float(q))
            y.append(max(hits) if len(hits) else xy[np.argmin(abs(xy[:,0]-q)),1])
        return np.c_[x,y,np.full_like(x,z)]

    @lru_cache(None)
    def rings(self,z):
        outer = self.section_points(z,self.u)
        inner = outer.copy()
        y = np.array([self.hull.roof(z,x) for x in outer[:,0]])
        inner[:,1] = np.minimum(y-.080,outer[:,1]-.035)
        return outer,inner

    def select(self,candidates,max_intervals):
        tops = np.array([self.rings(float(z))[0][:,:2] for z in candidates])
        keep = [0,len(candidates)-1]
        while len(keep)-1<max_intervals:
            worst = (-1,0)
            for a,b in zip(keep,keep[1:]):
                if b-a<2:
                    continue
                zz=candidates[a+1:b]
                weight = (zz-candidates[a])/(candidates[b]-candidates[a])
                approx = tops[a]+weight[:,None,None]*(tops[b]-tops[a])
                errors = np.linalg.norm(approx-tops[a+1:b],axis=2).max(axis=1)
                valid = np.minimum(zz-candidates[a],candidates[b]-zz)>.024
                errors = np.where(valid,errors,-1)
                j = int(np.argmax(errors))
                worst = max(worst,(float(errors[j]),a+1+j))
            if worst[0]<.014:
                break
            keep=sorted([*keep,worst[1]])
        return candidates[keep]

    def add(self,ship,color):
        ns = len(self.u)-1
        for a,b in zip(self.z,self.z[1:]):
            p,q = self.rings(float(a))
            r,s = self.rings(float(b))
            for j in range(ns):
                k = j+1
                ship.part('Deck fittings',[r[k],r[j],s[k],s[j]],
                          [p[k],p[j],q[k],q[j]],color,physics=False)


def replace(root,delete,parts):
    ship = root.find('ship')
    old = {int(p.get('instanceId')):p for p in ship.findall('part')}
    assert delete<=old.keys()
    group = next(g for g in ship.findall('./partGroups/group') if g.get('name')=='Deck fittings')
    prior = group.get('ids').split(',')
    members = {int(i) for i in prior}
    assert delete<=members and int(group.get('primary')) not in delete
    for number in sorted(delete):
        ship.remove(old[number])
    slot = list(ship).index(ship.find('partGroups'))
    assigned = []
    for i,new in enumerate(parts,start=max(old)+1):
        new.set('instanceId',str(i))
        ship.insert(slot,new)
        assigned.append(i)
        slot += 1
    group.set('ids',','.join([i for i in prior if int(i) not in delete]+[str(i) for i in assigned]))
    ship.set('description','Los Angeles I V3 | Raised starboard shoulder fairing and upper trim')
    return assigned


def readback_part_checks(world,hull):
    assert np.isfinite(world).all()
    assert np.all(world[:,:,0]>0)
    front = world[:,:4,2].mean(1)>world[:,4:,2].mean(1)
    assert front.all()
    volumes = np.array([volume(v,F) for v in world])
    jac = jacobians(world)
    assert np.all(volumes>0) and np.all(jac>0)
    buried,highest = [],[]
    for v in world:
        t = v[F]
        for w in (.04,.23,.5,.77,.96):
            z = float(v[4,2]+w*(v[0,2]-v[4,2]))
            seg = section(t,2,z,(0,1))
            low,high = seg[:,:,0].min(),seg[:,:,0].max()
            for u in (.03,.20,.5,.80,.97):
                x = float(low+u*(high-low))
                hits = crossing(seg,0,x)
                y = hull.roof(z,x)
                buried.append(y-min(hits))
                highest.append(max(hits)-y)
    return dict(minimum_root_embed_m=float(min(buried)),maximum_rise_m=float(max(highest)),
                min_volume_m3=float(volumes.min()),
                contacts_above_hull=int(sum(v<-.001 for v in buried)))


def check_joins(targets,world):
    keyed = defaultdict(list)
    for target,fit in zip(targets.reshape(-1,3),world.reshape(-1,3)):
        keyed[tuple(np.round(target,7))].append(fit)
    rows = [np.array(p) for p in keyed.values() if len(p)>1]
    max_error = max(float(np.linalg.norm(a[:,None,:]-a[None,:,:],axis=-1).max()) for a in rows)
    assert max_error<=.001
    return max_error


def fit_stats(fairing,parts,hull):
    triangles = parts[:,F].reshape(-1,3,3)
    zlo,zhi = triangles[:,:,2].min(1),triangles[:,:,2].max(1)
    lo,hi = fairing.limits
    errors,heights = [],[]
    for z in np.linspace(lo+.008,hi-.008,285):
        raw = fairing.section_points(float(z),np.linspace(.035,.965,23))
        group = triangles[(zlo<z)&(zhi>=z)]
        cut = section(group,2,float(z),(0,1))
        for x,y,_ in raw:
            side = crossing(cut,0,x)
            base = hull.roof(float(z),x)
            fit_top = max(base,max(side,default=base))
            errors.append(abs(fit_top-max(y,base)))
            heights.append(y-base)
    return dict(p95_exposed_height_error_m=float(np.quantile(errors,.95)),
                max_exposed_height_error_m=float(max(errors)),
                sampled_reference_max_rise_m=float(max(heights)))


def main(archive):
    metadata = json.loads((V2_WORK/'build_v2.json').read_text())
    assert digest(BASE)==metadata['na_sha256']
    src = Source(archive)
    assert src.obj_hash==metadata['obj_sha256']
    root = ET.parse(BASE).getroot()
    parts = root.findall('./ship/part')
    preserved = {int(p.get('instanceId')):ET.tostring(p) for p in parts}
    hull = HullSurface(parts[:metadata['hull_count']])
    offset = metadata['hull_count']+metadata['sail_and_controls_count']+1
    ranges = {}
    for name,n in metadata['details'].items():
        ranges[name] = set(range(offset,offset+n))
        offset += n
    removed = ranges['deck_long_outer']|ranges['deck_long_inner']
    assert all(mesh(parts[i-1])[0][:,0].max()<0 for i in removed)
    addition = Ship(src)
    plans = [
        ('outer',Fairing(src.groups['5'][1],hull,[0,.085,.22,.43,.65,.84,.917,.965,1],31),'272827'),
        ('inner',Fairing(src.groups['5'][7],hull,[0,.64,1],12),'282B29'),
    ]
    intervals = []
    for label,plan,color in plans:
        start = len(addition.ship)
        plan.add(addition,color)
        intervals.append((start,len(addition.ship)))
    ids = replace(root,removed,list(addition.ship))
    out = OUT/'Los_Angeles_I_V3.na'
    assert len(root.findall('./ship/part'))<=1500
    ET.indent(root,space='  ')
    ET.ElementTree(root).write(out,encoding='utf-8',xml_declaration=True)
    saved = ET.parse(out).getroot()
    live = {int(p.get('instanceId')):p for p in saved.findall('./ship/part')}
    assert (set(live)&set(preserved))==set(preserved)-removed
    for i in set(preserved)-removed:
        assert ET.tostring(live[i])==preserved[i], i
    world = np.array([decode(live[i]) for i in ids])
    all_world = np.array([decode(p) for p in live.values()])
    assert np.all(all_world[:,:4,2].mean(1)>all_world[:,4:,2].mean(1))
    stat = {}
    for (name,plan,color),(start,end) in zip(plans,intervals):
        region=world[start:end]
        measurements = readback_part_checks(region,hull)
        assert measurements['contacts_above_hull']==0
        stat[name] = dict(
            count=end-start,instances=ids[start:end],stations_m=plan.z.tolist(),
            minimum_world_x_m=float(region[:,:,0].min()),color=color,
            **measurements,**fit_stats(plan,region,hull))
    result = dict(sha256=digest(out),v2_sha256=digest(BASE),source_obj_sha256=src.obj_hash,
                  source_scale=metadata['scale'],parts=len(live),forward_701_parts=len(live),
                  unchanged_parts=len(preserved)-len(removed),removed_ids=sorted(removed),
                  new_ids=ids,max_shared_vertex_gap_m=check_joins(np.array(addition.seams),world),
                  orientation={'bow':'+Z','up':'+Y','right_in_game':'+X',
                               'asset_right_side_x_sign':-1,'applied_to_target':[[-1,0,0],[0,1,0],[0,0,1]]},
                  areas=stat,game_runtime_test=False)
    (HERE/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    compact = dict(result)
    compact.pop('removed_ids')
    compact.pop('new_ids')
    for a in compact['areas'].values():
        a.pop('instances')
        a.pop('stations_m')
    print(json.dumps(compact,indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]))
