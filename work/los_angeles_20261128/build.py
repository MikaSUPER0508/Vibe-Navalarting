from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

from sections import section, crossing
from study import SCALE, load, components, indices

NATIVE = Path('C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts')
sys.path.insert(0, str(NATIVE))
from native_geometry import F, make_vertex_hull, mesh, volume

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'outputs' / 'Los_Angeles_I'
DIVISIONS = 16
WATERLINE = 0.0


def round_color(rgb):
    return ''.join(f'{round(v):02X}' for v in rgb)


class Source:
    def __init__(self, archive):
        self.archive = archive
        self.v, self.uv, self.objects, self.textures, self.obj_hash = load(archive)
        self.groups = {
            name: [self.v[indices(g)] for g in components(self.v, self.objects[name])]
            for name in ('5', 'rudders_7', 'sailplanes_8', 'sternplanes_9', 'sail_surfaced_10')
        }
        self.hull = self.groups['5'][0]
        self.zmin = float(self.hull[:,:,2].min())
        self.zmax = float(self.hull[:,:,2].max())
        c = np.load(HERE/'source_hull_colors.npy')
        red = c[:,3] > 1.32*c[:,4] + 7
        self.black = round_color(np.median(c[(c[:,1]>.15)&(~red),3:6],axis=0))
        self.red = round_color(np.median(c[(c[:,1]<-.15)&red,3:6],axis=0))

    @lru_cache(None)
    def raw_ring(self, z):
        lookup = float(np.clip(z,self.zmin+0.00002,self.zmax-0.001))
        segments = section(self.hull,2,lookup,(0,1))
        points = segments.reshape(-1,2)
        ymin,ymax = points[:,1].min(),points[:,1].max()
        cy = (ymin+ymax)/2
        if ymin < WATERLINE < ymax:
            xwater = max(abs(crossing(segments,1,WATERLINE)),default=0.001)
            angle_water = np.arctan2(WATERLINE-cy,xwater)
        else:
            angle_water = -np.pi/2+.024 if ymin >= WATERLINE else np.pi/2-.024
        upper = np.linspace(angle_water,np.pi-angle_water,DIVISIONS+1)[:-1]
        lower = np.linspace(np.pi-angle_water,2*np.pi+angle_water,DIVISIONS+1)[:-1]
        angles = np.r_[upper,lower]
        radial = np.c_[np.cos(angles),np.sin(angles)]
        matrix = segments - [0,cy]
        a = matrix[:,0]
        edge = matrix[:,1]-a
        cross = lambda p,q: p[...,0]*q[...,1]-p[...,1]*q[...,0]
        den = cross(radial[:,None,:],edge[None,:,:])
        with np.errstate(divide='ignore',invalid='ignore'):
            t = cross(a,edge)[None,:]/den
            u = cross(a[None,:,:],radial[:,None,:])/den
        admissible = (u>=-1e-8)&(u<=1+1e-8)&(t>=0)&np.isfinite(t)
        radius = np.where(admissible,t,-np.inf).max(axis=1)
        if not np.isfinite(radius).all():
            raise ValueError(f'Open outer profile at {z}')
        # Choose the outer intact side wherever the OBJ has local recesses.
        mirror = (DIVISIONS-np.arange(len(radial))) % len(radial)
        radius = np.maximum(radius,radius[mirror])
        xy = radius[:,None]*radial + [0,cy]
        xy[[DIVISIONS//2,3*DIVISIONS//2],0]=0
        if ymin < WATERLINE < ymax:
            xy[[0,DIVISIONS],1] = WATERLINE
        wall = min(.36,.42*float(radius.min()))
        inner = np.c_[xy-wall*radial,np.full(len(radial),z)]
        return np.c_[xy,np.full(len(radial),z)],inner,cy

    @lru_cache(None)
    def ring(self, z):
        outer,inner,cy = self.raw_ring(z)
        first,last = 34.55,39.18
        if first < z < last:
            # Fair the narrow local recesses into the underlying continuous skin.
            before,before_inner,_ = self.raw_ring(first)
            after,after_inner,_ = self.raw_ring(last)
            u = (z-first)/(last-first)
            target = (1-u)*before + u*after
            target_inner = (1-u)*before_inner + u*after_inner
            under = (target[:,1]<-.10) & (target[:,1]>-2.15)
            outer,inner = outer.copy(),inner.copy()
            outer[under,:2] = target[under,:2]
            inner[under,:2] = target_inner[under,:2]
        return outer,inner,cy


def choose_stations(source,n):
    start,end = source.zmin+.12,source.zmax-.045
    zs0 = np.unique(np.r_[np.linspace(start,end,470), source.hull[:,:,2].ravel()])
    zs = np.unique(np.r_[start,end,zs0[(zs0>start)&(zs0<end)]])
    zs = np.array([z for i,z in enumerate(zs) if i==0 or i==len(zs)-1 or
                   (z-zs[i-1]>.0005 and end-z>.0005)])
    levels = np.array([source.ring(float(z))[0][:,:2] for z in zs])
    chosen = [0,len(zs)-1]
    while len(chosen)<n:
        worst = (-1,0)
        for a,b in zip(chosen,chosen[1:]):
            if b<=a+1:
                continue
            u = (zs[a+1:b]-zs[a])/(zs[b]-zs[a])
            approx = levels[a]+u[:,None,None]*(levels[b]-levels[a])
            errors = np.linalg.norm(approx-levels[a+1:b],axis=2).max(axis=1)
            viable = np.minimum(zs[a+1:b]-zs[a],zs[b]-zs[a+1:b]) >= .065
            errors = np.where(viable,errors,-1)
            j = errors.argmax()
            worst = max(worst,(float(errors[j]),a+1+int(j)))
        if worst[0] < .018:
            break
        chosen.append(worst[1])
        chosen.sort()
    return zs[chosen], zs, levels


class Ship:
    def __init__(self, source):
        self.source = source
        self.root = ET.Element('root')
        self.ship = ET.SubElement(
            self.root,'ship',author='Liry-1',
            description='Los Angeles I | Native OBJ hull | Propeller omitted',
            alwaysgeneratenewthumbnail='True',hornType='1',hornPitch='1',tracerCol='E53D4FFF')
        self.groups = defaultdict(list)
        self.seams = []

    def part(self, group, front, back, color, physics=True):
        verts = np.vstack([front,back])
        if volume(verts,F) < 0:
            verts = verts[[1,0,3,2,5,4,7,6]]
        if verts[:4,2].mean() <= verts[4:,2].mean():
            raise ValueError(f'Invalid forward layout in {group}')
        iid = len(self.ship)+1
        try:
            p = make_vertex_hull(iid,verts,color,gloss=.14,armor=10,physics=physics,decimals=6)
        except ValueError as error:
            raise ValueError(f'{group} / {iid}: {verts.tolist()}') from error
        self.ship.append(p)
        self.groups[group].append(str(iid))
        self.seams.append(verts)

    def shell(self, stations):
        src = self.source
        rings = [src.ring(float(z)) for z in stations]
        for (rear,rin,_),(front,fin,_) in zip(rings,rings[1:]):
            for j in range(len(rear)):
                k = (j+1)%len(rear)
                is_red = j >= DIVISIONS and np.mean([rear[j,1],rear[k,1],front[j,1],front[k,1]]) < WATERLINE
                group = 'Lower hull' if is_red else 'Upper hull'
                color = src.red if is_red else src.black
                self.part(group,[front[j],front[k],fin[j],fin[k]],
                          [rear[j],rear[k],rin[j],rin[k]],color)
        ends = [(src.zmin,stations[0]),(stations[-1],src.zmax)]
        for lo,hi in ends:
            b,_,cb = src.ring(float(lo))
            f,_,cf = src.ring(float(hi))
            # Pair two radial sectors into one closed four-corner cap cell.
            cy_b,cy_f = (WATERLINE,WATERLINE) if lo < 0 else (cb,cf)
            ob,of = [0,cy_b,lo],[0,cy_f,hi]
            m = len(b)
            for j in range(0,m,2):
                k,l = (j+1)%m,(j+2)%m
                color = src.red if j>=DIVISIONS and np.mean([b[k,1],f[k,1]])<WATERLINE else src.black
                front,back = [f[j],f[k],of,f[l]],[b[j],b[k],ob,b[l]]
                # Alternating the in-plane orientation makes each shared
                # radial face use the same diagonal on both neighboring cells.
                if (j//2)%2:
                    front,back = front[::-1],back[::-1]
                self.part('Hull end caps',front,back,color)

    def foil(self, group, triangles, span, stations, chords, base_extension=0.,
             color=None, blur=0.):
        thickness = 1-span
        ordinates = triangles[:,:,span]
        lo,hi = float(ordinates.min()),float(ordinates.max())
        full = np.unique(np.r_[lo,stations,hi])
        sl = full[(full>=lo)&(full<=hi)]
        plates = []
        for j,pos in enumerate(sl):
            query = float(np.clip(pos,lo+max(.001,blur),hi-max(.001,blur)))
            profile = section(triangles,span,query,(2,thickness))
            outline = profile.reshape(-1,2)
            aft,fore = outline[:,0].min(),outline[:,0].max()
            os = np.array(chords)*(fore-aft)+aft
            lower,upper = [],[]
            # A small rounded closure keeps every native solid positive.
            for z in os:
                q = np.clip(z, aft+.00002, fore-.00002)
                hit = crossing(profile,0,q)
                if not len(hit):
                    near = outline[np.argmin(abs(outline[:,0]-q)),1]
                    hit = [near]
                mid = (min(hit)+max(hit))/2
                radius = max(.004,(max(hit)-min(hit))/2)
                lower.append(mid-radius)
                upper.append(mid+radius)
            p = np.empty((len(os),2,3))
            p[:,:,span] = pos
            p[:,:,2] = os[:,None]
            p[:,:,thickness] = np.c_[lower,upper]
            plates.append(p)
        if base_extension:
            end = 0 if base_extension<0 else -1
            ext = plates[end].copy()
            ext[:,:,span] += base_extension
            plates.insert(0 if end==0 else len(plates),ext)
        for a,b in zip(plates,plates[1:]):
            for j in range(len(chords)-1):
                part_color = color
                if part_color is None:
                    average_y = np.mean(np.r_[a[j:j+2,:,1].ravel(),b[j:j+2,:,1].ravel()])
                    part_color = self.source.red if average_y < WATERLINE else self.source.black
                self.part(group,[a[j+1,0],a[j+1,1],b[j+1,0],b[j+1,1]],
                          [a[j,0],a[j,1],b[j,0],b[j,1]],part_color,physics=False)

    def finish(self,path):
        pg = ET.SubElement(self.ship,'partGroups')
        for number,(name,ids) in enumerate(self.groups.items()):
            g = ET.SubElement(pg,'group',name=name,hotkey=str(number) if number<10 else '-1',
                              primary=ids[0],ids=','.join(ids))
        ET.indent(self.root,space='  ')
        ET.ElementTree(self.root).write(path,encoding='utf-8',xml_declaration=True)
        return len(self.seams)


def main(archive):
    src = Source(archive)
    ship = Ship(src)
    stations,refz,refpts = choose_stations(src,33)
    ship.shell(stations)
    g = src.groups
    black = src.black
    ship.foil('Sail',g['sail_surfaced_10'][0],1,
              [5.54,5.75,6.3,7.3,8.2,9.2,10.15,10.8,11.19,11.32],
              [0,.018,.045,.09,.16,.26,.4,.56,.72,.84,.92,.97,1],
              base_extension=-.26,color=black,blur=.012)
    for direction, faces in zip((-1,1),g['sailplanes_8']):
        ship.foil('Sail planes',faces,0,
                  np.array([1.3,2.2,3.3,4.35])*direction,
                  [0,.08,.22,.42,.65,.86,1],
                  base_extension=-.22*direction,color=black,blur=.015)
    for direction, fixed, moving in [(-1,g['5'][2],g['sternplanes_9'][0]),
                                     (1,g['5'][3],g['sternplanes_9'][1])]:
        tail = np.concatenate([fixed,moving])
        # Trim away the internal hinge root in the render proxy, then extend it
        # inside the pressure hull so the joint is supported.
        ship.foil('Stern planes',tail,0,
                  np.array([1.75,2.4,3.4,4.65,5.72,6.15])*direction,
                  [0,.055,.14,.29,.49,.69,.85,.95,1],
                  base_extension=-.33*direction,blur=.020)
    ship.foil('Upper rudder',g['rudders_7'][0],1,[1.7,2.0,3.25,4.7,6.4,7.26],
              [0,.065,.18,.38,.6,.78,.92,1],base_extension=-.28,color=black,blur=.02)
    ship.foil('Lower rudder',g['rudders_7'][1],1,[-4.9,-4.24,-3.36,-2.5,-1.48,-1.22],
              [0,.065,.18,.38,.6,.78,.92,1],base_extension=.32,color=src.red,blur=.02)
    path = OUT/'Los_Angeles_I.na'
    count = ship.finish(path)
    if count > 1500:
        raise ValueError(f'{count} parts exceeds the 1500-part limit')
    np.savez(HERE/'build_data.npz',targets=ship.seams,stations=stations,refz=refz,refpts=refpts)
    info = dict(source_archive=str(archive),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                obj_sha256=src.obj_hash,scale=SCALE,forward='+Z',waterline_y=WATERLINE,
                colors={'above':src.black,'below':src.red},hull_length_m=src.zmax-src.zmin,
                count=count, groups={name:len(ids) for name,ids in ship.groups.items()},
                excluded=['prop_6','masts/periscopes','animatedflag_11','crew_12','tube1-4 decals'])
    print(json.dumps(info,indent=2,ensure_ascii=False))
    (HERE/'build.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
