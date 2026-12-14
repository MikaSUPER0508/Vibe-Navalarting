from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

from layout import D, collect, np
from study import texture
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d

SKILL = Path.home() / ".codex/skills/navalart-native-shipwright/scripts"
sys.path.insert(0, str(D if (D / "native_geometry.py").exists() else SKILL))
import native_geometry as native

F = native.F
FLIP = [1, 0, 3, 2, 5, 4, 7, 6]
MODEL = D / "Alaska_Hull_68.81x.na"
COLORS = {
    "Underwater hull": "8C3432",
    "Waterline lower": "3E4A50",
    "Waterline": "292D2F",
    "Topsides": "777C7A",
    "Main deck": "52575A",
    "Raised deck": "50565A",
    "Flight deck": "464C50",
    "Raised structure": "777C7A",
    "Bow bulwark": "777C7A",
}
MIN_WIDTH = .0018


def cut(tri, axis, value):
    sides = np.array([[0, 1], [1, 2], [2, 0]])
    below = tri[:, :, axis] < value
    face, edge = np.where(below[:, sides[:, 0]] != below[:, sides[:, 1]])
    a, b = tri[face, sides[edge, 0]], tri[face, sides[edge, 1]]
    frac = (value - a[:, axis]) / (b[:, axis] - a[:, axis])
    return (a + frac[:, None] * (b - a)).reshape(-1, 2, 3)


class Field:
    def __init__(self, triangles, uvs=None):
        self.tri = triangles
        self.uvs = uvs
        yz = triangles[:, :, 1:]
        a, b, c = yz.transpose(1, 0, 2)
        self.a, self.ab, self.ac = a, b-a, c-a
        d = self.ab[:, 0]*self.ac[:, 1]-self.ab[:, 1]*self.ac[:, 0]
        self.good = abs(d) > 1e-9
        self.det = np.where(self.good, d, 1)

    def hits(self, y, z):
        dy, dz = np.asarray(y)[..., None]-self.a[:, 0], np.asarray(z)[..., None]-self.a[:, 1]
        v = (dy*self.ac[:, 1]-dz*self.ac[:, 0])/self.det
        w = (self.ab[:, 0]*dz-self.ab[:, 1]*dy)/self.det
        mask = (v >= -1e-6) & (w >= -1e-6) & (v+w <= 1+1e-6) & self.good
        x = (1-v-w)*self.tri[:, 0, 0]+v*self.tri[:, 1, 0]+w*self.tri[:, 2, 0]
        return np.where(mask, abs(x), -1), v, w

    def width(self, y, z):
        return self.hits(y, z)[0].max(axis=-1)

    def color(self, y, z, tex):
        x, v, w = self.hits(y, z)
        i = np.argmax(x, axis=-1)
        row = np.arange(len(i))
        v, w = v[row, i], w[row, i]
        uv = (1-v-w)[:, None]*self.uvs[i, 0] + v[:, None]*self.uvs[i, 1] + w[:, None]*self.uvs[i, 2]
        h, wid = tex.shape[:2]
        return tex[(np.mod(1-uv[:, 1], 1)*h).astype(int), (np.mod(uv[:, 0], 1)*wid).astype(int)], x[row, i] >= 0


def section_ends(t, y):
    v = cut(t, 1, y).reshape(-1, 3)
    return v[:, 2].min(), v[:, 2].max()


def width_on_deck(t, z):
    q = cut(t, 2, z).reshape(-1, 3)
    if len(q):
        v = q[np.argmax(abs(q[:, 0]))]
        return abs(v[0]), v[1]
    raise ValueError(("Missing deck", z))


def smooth_width(points, lower, upper, frequency=2300):
    # In each shared longitudinal rail, remove the slope breaks caused by
    # the OBJ triangulation. End values are constrained by the actual stem.
    r = np.linspace(0, 1, frequency + 1)
    interpolated = PchipInterpolator(np.linspace(0, 1, len(points)), points)(r)
    smooth = gaussian_filter1d(interpolated, frequency / (len(points) - 1) * .70, mode="nearest")
    fade = np.minimum(1., np.minimum(r, 1-r)*16)
    smooth = interpolated+(smooth-interpolated)*fade
    smooth[[0,-1]] = lower, upper
    return PchipInterpolator(r, np.maximum(smooth, MIN_WIDTH))


def make_grid(objs, ref):
    shell_ids = ref[ref < 10000]
    hull = objs[2]
    field = Field(hull.vertices[hull.faces[shell_ids]], hull.uv[shell_ids])
    lower = field.tri[field.tri[:, :, 1].max(1) <= 1e-6]
    # Ignore nearby bottoms of deckhouses when identifying the curved deck.
    deck = objs[5]
    c = deck.components()
    fore = deck.vertices[deck.faces[c[0]]]
    aft = deck.vertices[deck.faces[c[5]]]
    aft_top = float(aft[:, :, 2].min())
    fore_top = float(fore[:, :, 2].max())
    aft_y = float(aft[:, :, 1][aft[:, :, 2] == aft_top][0])
    fore_y = float(fore[:, :, 1][fore[:, :, 2] == fore_top][0])
    aft_join, fore_join = -72., 74.

    def source_deck(z):
        if z <= -60.099:
            return width_on_deck(aft, np.clip(z, aft_top+2e-7, -60.0993))
        if z >= 13.3492:
            return width_on_deck(fore, np.clip(z, 13.3492, fore_top-2e-7))
        dz = [-60.099,-56.823,-44.01,-35.368,-31.192,-24.29,-17.381,-9.792,-2.133,13.3492]
        dy = [6.516,6.516,6.59,6.69,6.69,6.771,6.847,6.929,7.019,7.287]
        y = np.interp(z, dz, dy)
        if -56.823 <= z <= 13.3492:
            xz = [-56.823,-44.011,-35.368,-31.192,-24.29,-17.381,-9.792,-2.133,13.3492]
            xs = [11.409,11.457,11.491,11.505,11.498,11.505,11.539,11.581,11.65]
            return np.interp(z,xz,xs), y
        # The lower quarterdeck continues under the rounded flight deck.
        return np.interp(z,[-60.099,-56.823],[11.28,11.409]), y

    tex = texture("usn_cgn_alaska_tx.jpg")
    wlims = section_ends(lower, -1e-5)
    z_uv = np.linspace(wlims[0]+.06, wlims[1]-.06, 211)
    uv_heights = np.linspace(.29, 2.5, 234)
    bands = []
    for z in z_uv:
        col, valid = field.color(uv_heights, z, tex)
        dark = valid & (col.max(1)<78) & (col.min(1)>18)
        dark &= (col[:,0].astype(float)-col[:,2] < 32)
        q = uv_heights[np.flatnonzero(dark)]
        # Bright texture details are isolated. Follow the continuous dark
        # swath, discarding disconnected dark patches above it.
        runs = np.split(q,np.flatnonzero(np.diff(q)>.06)+1)
        run = max(runs,key=len)
        bands.append(run[-1]+.005 if len(run)>18 else np.nan)
    bands = np.array(bands)
    valid = np.isfinite(bands)
    bands = np.interp(z_uv,z_uv[valid],bands[valid])
    bands = gaussian_filter1d(bands, 3.2, mode="nearest")
    water = PchipInterpolator(z_uv,bands,extrapolate=False)

    def uv_band(z):
        return float(water(np.clip(z,z_uv[0],z_uv[-1])))

    def underside(z):
        points = cut(lower, 2, z).reshape(-1, 3)
        return float(points[:,1].min())

    # The lower end rails follow the actual bow bulb and aft run. Values are
    # sampled on the source's lateral contour at each height, not cropped
    # from parallel upright stations.
    rows = np.array([0,.013,.042,.082,.138,.215,.274,.34,.41,.473,.534,.60,.73,.86,1.])
    y_bow_floor = round(float(lower[:, :, 1].min()),7)
    z_bow_floor = float(lower[:,:,2][lower[:,:,1].argmin()//3,lower[:,:,1].argmin()%3])
    aft_bottom = -.00005 + underside(aft_join)
    stern_start = section_ends(lower, aft_bottom+0.0002)[0]

    def lower_row(u, z, zone):
        if zone == "mid":
            bot = underside(z)
            return (1-u)*bot if u>0 else bot + .00032, z
        if zone == "bow":
            bot = underside(fore_join+(z_bow_floor-fore_join)*z)
            terminal_y = min(-1e-6, (1-u)*y_bow_floor+.00038)
            terminal_z = section_ends(lower, terminal_y)[1]
            if u==0:
                return bot+.00032, fore_join+(z_bow_floor-fore_join)*z
            return min(0., (1-u)*bot), fore_join+(terminal_z-fore_join)*z
        bot_z = aft_join+(stern_start-aft_join)*z
        bot = underside(bot_z)
        terminal_y = min(-1e-6,(1-u)*(aft_bottom+.00027))
        terminal_z = section_ends(lower,terminal_y)[0]
        if u==0:
            return bot+.00032, bot_z
        return min(0.,(1-u)*bot), aft_join+(terminal_z-aft_join)*z

    upper_rows = np.array([0,.31,1,1.5,2.,2.48,3.,4.])

    def upper_row(u, z, zone):
        if zone == "mid":
            dz, bank_z = z, z
            top = source_deck(z)[1]
        else:
            j, tip, dy, k = (fore_join,fore_top,fore_y,1) if zone=="bow" else (aft_join,aft_top,aft_y,0)
            dz = j+(tip-j)*z
            bank_z = j+(wlims[k]-j)*z
            top = source_deck(dz)[1]
        p = uv_band(bank_z)
        if u <= 1:
            y = np.interp(u, [0,.31,1], [0,.34,p])
            tip_y = np.interp(u,[0,.31,1],[0,.34,uv_band(wlims[k])]) if zone!="mid" else y
        else:
            frac=np.clip((u-1)/2,0,1)
            y = p+(top-.25-p)*frac
            tip_y=uv_band(wlims[k])+(dy-.25-uv_band(wlims[k]))*frac if zone!="mid" else y
            if u==4:
                y=top
                if zone!="mid":tip_y=dy
        if zone=="mid":
            return float(y), float(z)
        if u==0:
            end=wlims[k]
        elif u==4:
            end=tip
        else:
            end=section_ends(field.tri,tip_y)[k]
            # Below the foredeck tip the skin ends along the raked stem.
            # The slight deliberate shortening at the deck seam preserves
            # the attached bulwark without generating a second face there.
            if k==1 and u>=2:
                end-=.04*((u-2)/2)
        return float(y), float(j+(end-j)*z)

    aft_r = [1,.996,.989,.978,.963,.944,.920,.888,.848,.798,.737,.663,.574,.47,.34,.19,0]
    bow_r = [0,.16,.30,.43,.54,.63,.71,.78,.835,.88,.915,.944,.966,.981,.990,.996,1]
    mid = [-72,-69.031,-65.3,-60.099,-58.4,-56.823,-54.15,-51,-44.011,-38.6,-35.368,-31.192,
           -24.29,-17.381,-9.792,-2.133,5,13.3492,18.407,23,28.212,35,42.992,
           49,53.665,55.86,61.172,64.578,65.78,68.975,71.5,74]
    stations = [(p,"stern") for p in aft_r[:-1]]+[(p,"mid") for p in mid]+[(p,"bow") for p in bow_r[1:]]

    # Build all frames on a shared grid. Reuse the end coordinate at the
    # zone boundaries so the bottom shell, waterline and decks meet there.
    rails = []
    issues = []
    for ir, u in enumerate(np.r_[rows,upper_rows[1:]]):
        is_lower=ir<len(rows)
        function=lower_row if is_lower else upper_row
        layer=[]
        for zone in ("stern","mid","bow"):
            sz=[v for v,k in stations if k==zone]
            vals=np.array(([0]+sz) if zone=="bow" else (sz+[0]) if zone=="stern" else sz)
            flipped=zone=="stern"
            if flipped:vals=vals[::-1]
            start,end=vals.min(),vals.max()
            xx=np.linspace(start,end,181)
            line=np.array([function(u,z,zone) for z in xx])
            raw=np.concatenate([field.width(batch[:,0],batch[:,1]) for batch in np.array_split(line,12)])
            if is_lower and ir==len(rows)-1:
                # Exactly on the color break the authored bow uses two
                # differently tessellated edges. Use their shared limit.
                raw=field.width(line[:,0]-1e-5,line[:,1])
            if not is_lower and u==4:
                raw=np.array([source_deck(z)[0] for z in line[:,1]])
            if not is_lower and u==3:
                roofs=np.array([source_deck(z)[0] for z in line[:,1]])
                # The deck lies above the last fitted strake. Near the step
                # the source shell also has an upper overhang; sample the
                # lower structural landing rather than the overhang.
                raw=np.where(abs(raw-roofs)<.6,raw,roofs)
            if zone!="mid":
                if is_lower and u==0:
                    # A tiny finite cross-section keeps the lowest bulb cell
                    # a valid six-faced solid while meeting the source floor.
                    raw[-1]=MIN_WIDTH
                else:
                    original=raw[-1]
                    if original < .25 or (not is_lower and u==4):
                        raw[-1]=MIN_WIDTH
            good=raw>=0
            if np.count_nonzero(good)<len(raw)-2:
                issues.append((zone,int(ir),int(np.count_nonzero(~good)),xx[~good].round(4).tolist()))
            raw=np.interp(xx,xx[good],raw[good])
            trace=smooth_width(raw,raw[0],raw[-1])
            out=np.array([[float(trace((z-start)/(end-start))),*function(u,z,zone)] for z in vals])
            if u==1 and is_lower:
                out[:,1]=0
            if flipped:out=out[::-1][:-1]
            if zone=="bow":out=out[1:]
            layer.extend(out)
        rails.append(layer)
    grid=np.array(rails).transpose(1,0,2)
    return grid, stations, rows, upper_rows, z_uv, bands, issues


def corners(lo, hi):
    return np.array([hi[1]*[-1,1,1],hi[1],hi[0]*[-1,1,1],hi[0],
                     lo[1]*[-1,1,1],lo[1],lo[0]*[-1,1,1],lo[0]])


def serialize(i, vertices, group):
    v=np.asarray(vertices,float)
    center=np.round(v.mean(0))
    elem=native.make_vertex_hull(i,v,COLORS[group],gloss=0.,armor=5.,physics=True,decimals=7)
    # Integer origins preserve local-to-world single precision at shared
    # coordinates without a different centroid rounding at each interface.
    vd=elem.find("vertexData")
    for j,k in enumerate(native.PRE):
        for ax,val in zip("xyz",v[j]-center):
            vd.set(k+ax,f"{val:.7f}")
    for ax,val in zip("xyz",center):
        elem.find("position").set(ax,str(int(val)))
    return elem


def make_part_sets(grid, n_lower):
    result=[]
    g=grid
    for i in range(len(g)-1):
        for r in range(len(g[i])-1):
            if r<n_lower-1:
                label="Underwater hull"
            elif r==n_lower-1:
                label="Waterline lower"
            elif r==n_lower:
                label="Waterline"
            elif r==len(g[i])-2:
                label="Main deck"
            else:
                label="Topsides"
            result.append((corners(g[i,r:r+2],g[i+1,r:r+2]),label,("grid",i,r)))
    return result


def raised_decks(grid):
    result=[]
    profile_z=[-60.099,-35.368,-9.792,-2.133,13.3492,18.407,21.372,28.212,42.992,53.665,61.172]
    profile_y=[9.193,9.193,9.193,9.365,9.716,9.833,9.902,10.06,10.562,10.913,11.202]
    shear=PchipInterpolator(profile_z,profile_y)
    flight_edge=grid[np.argmin(abs(grid[:,-1,2]+56.823)),-1,0]
    for i,(a,b) in enumerate(zip(grid[:-1,-1],grid[1:,-1])):
        if a[2]<-60.099001 or b[2]>61.172001:
            continue
        footprint=np.array([a,b])
        z=footprint[:,2]
        if a[2]>=18.407-1e-7:
            footprint[:,0]=np.interp(z,[18.407,53.665,61.172],[7.225,7.225,3.434])
        elif b[2]<=-56.823+1e-7:
            footprint[:,0]=np.interp(z,[-60.099,-56.823],[8.636,flight_edge])
        top=footprint.copy()
        top[:,1]=shear(np.clip(z,profile_z[0],profile_z[-1]))
        underside=top.copy()
        underside[:,1]-=.25
        for lower,upper,label in [(footprint,underside,"Raised structure"),
                                  (underside,top,"Flight deck" if b[2]<=-35.368+1e-7 else "Raised deck")]:
            v=corners(np.array([lower[0],upper[0]]),np.array([lower[1],upper[1]]))
            result.append((v,label,("deck",i,label)))
    return result


def bow_bulwark(grid):
    base_z=np.array([65.78,68.975,79.359,83.618,87.458,90.059,93.719,97.999,101.509,104.612,105.961])
    top_z=[65.78,68.975,79.359,83.618,87.458,90.07,93.84,98.32,102.62,106.11,107.901]
    top_y=[10.689,10.807,11.335,11.62,11.82,11.979,12.21,12.47,12.77,12.995,13.113]
    top_x=[10.38,10.16,8.78,8.06,7.34,6.72,5.79,4.43,2.71,1.09,MIN_WIDTH]
    fit=PchipInterpolator(base_z,np.c_[top_x,top_y,top_z])
    base=grid[grid[:,-1,2]>=65.78-1e-7,-1]
    q=fit(np.clip(base[:,2],base_z[0],base_z[-1]))
    q[-1,0]=MIN_WIDTH
    result=[]
    for side in [-1,1]:
        panel=[]
        for bottom,top in zip(base,q):
            inner_b=bottom.copy()
            inner_b[0]=max(0,bottom[0]-.17)
            inner_t=top.copy()
            inner_t[0]=max(0,top[0]-.09)
            quad=np.array([top,inner_t,bottom,inner_b])
            quad[:,0]*=side
            panel.append(quad)
        for i,(a,b) in enumerate(zip(panel,panel[1:])):
            result.append((np.r_[b,a],"Bow bulwark",("bulwark",side,i)))
    return result


def main():
    objs,meta,src,labels,ref=collect()
    grid,stations,lr,ur,z_uv,bands,issues=make_grid(objs,ref)
    solid=make_part_sets(grid,len(lr))+raised_decks(grid)+bow_bulwark(grid)
    print("grid",grid.shape,"minimum increments",np.min(np.diff(grid[:,:,1],axis=1)),
          "parts",len(solid),"field misses",issues,flush=True)
    bad=[]
    for v,grp,key in solid:
        if native.volume(v,F)<0:v[:]=v[FLIP]
        if native.volume(v,F)<=1.e-8 or v[:4,2].mean()<=v[4:,2].mean()+1e-6:
            bad.append((key,native.volume(v,F),v.tolist()))
    print("bad",len(bad),bad[:7],flush=True)
    assert not bad
    root=ET.Element("root")
    ship=ET.SubElement(root,"ship",description="Alaska | 68.81x OBJ | Solid native hull",
                       alwaysgeneratenewthumbnail="True",hornType="1",hornPitch="1",tracerCol="E53D4FFF")
    groups=defaultdict(list)
    for i,(v,group,key) in enumerate(solid,1):
        ship.append(serialize(i,v,group))
        groups[group].append(i)
    group_root=ET.SubElement(ship,"partGroups")
    for j,(name,ids) in enumerate(groups.items()):
        ET.SubElement(group_root,"group",name=name,hotkey=str(j+1),primary=str(ids[0]),ids=",".join(map(str,ids)))
    ET.indent(root)
    ET.ElementTree(root).write(MODEL,encoding="utf-8",xml_declaration=True)
    assert len(solid)<=1500
    np.savez_compressed(D/"construction.npz",grid=grid,expected=np.array([v for v,_,_ in solid]),
                        water_z=z_uv,water_y=bands,stations=stations,source=src,labels=labels,ref=ref,
                        names=np.array([group for _,group,_ in solid]),grid_part_count=(grid.shape[0]-1)*(grid.shape[1]-1))
    meta.update(dict(axis="+Z bow, +Y up, X centerline at 0",translation_xyz_m=[0,0,0],
                     model_sha256=sha256(MODEL.read_bytes()).hexdigest(),total_parts=len(solid),
                     part_counts={k:len(v) for k,v in groups.items()},
                     uv_band_m=[float(bands.min()),float(bands.max())],trace_fallback=issues,
                     main_hull_shape_xyz_m=[2*float(grid[:,:,0].max()),*np.ptp(grid.reshape(-1,3),axis=0)[1:]]))
    (D/"Build.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    print(meta,flush=True)


if __name__=="__main__":
    main()
