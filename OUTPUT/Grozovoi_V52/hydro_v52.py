from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
import json
import sys

import numpy as np

from extract_v52 import D, BASE, SPECS, ASSEMBLY, digest

SKILL = Path.home() / '.codex/skills/navalart-native-shipwright/scripts'
sys.path.insert(0, str(SKILL))
import native_geometry as N

F = np.float32
WATERLINE = .125
TARGET_MASS = 3600.


def vector(node, attrs='xyz'):
    return np.array([float(node.get(k)) for k in attrs], dtype=F)


def density(armor):
    return min(F(100), max(F(.1), F(max(0, armor))*F(.008)))


def read(path):
    root = ET.parse(path).getroot()
    ship = root.find('ship')
    return root, ship, {int(p.get('instanceId')): p for p in ship.findall('part')}


@dataclass(frozen=True)
class Rows:
    ids: np.ndarray
    positions: np.ndarray
    masses: np.ndarray
    volumes: np.ndarray


class Hydro:
    def __init__(self):
        self.spec = json.loads(SPECS.read_text(encoding='utf-8'))
        assert self.spec['assembly_sha256'] == digest(ASSEMBLY)
        self.subparts = {k: [ET.fromstring(xml) for xml in v['parts']]
                         for k, v in self.spec['custom'].items()}

    def mass_volume(self, part, scale):
        code = part.get('id')
        if part.get('modname'):
            k = self.spec['mods'][code]
            x, y, z = map(F, k['box'])
            vol = F(((x*x + y*y) + z*z)*scale)
            rho = F(k['density'] or (2. if k['builderClass'] == 1 else .25))
            return F(vol*rho), vol
        k = self.spec['stock'][code]
        if k['weight_override'] >= 0:
            weight = F(k['weight_override'])
            return weight, F(weight * scale)
        armor = int(part.find('armor').get('value')) if k['class'] == 0 else k['armor']
        if code == '701':
            n = part.find('vertexData')
            a, b, c = np.ptp(np.array([vector(n, [r+k for k in 'xyz']) for r in N.PRE], dtype=F), axis=0)
            cap = max(F(.01), (a*b)*c)
        elif code == '0':
            d = part.find('data')
            h, l, a, b = vector(d, ('height', 'length', 'frontWidth', 'backWidth'))
            cap = max(F(.01), (h*l)*max(a,b))
        else:
            cap = F(k['volume'])
        if code == '1629':
            assert 'Part_Counterweight' in k['components']
            rho = F(part.find('counterweight').get('density'))
            assert F(.1) <= rho <= F(3000.)
        else:
            rho = F(k['density']) if k['class'] == 4 or k['density_override'] else density(armor)
        volume = F(cap*scale)
        return F(volume*rho), volume

    def rows(self, parts):
        ids, positions, masses, volumes = [], [], [], []
        for i, p in parts.items():
            pos = vector(p.find('position'))
            scale = vector(p.find('scale'))
            if p.get('isCustomPart') == 'true':
                center = vector(p.find('customPart'), ('cx', 'cy', 'cz'))
                rot = N.rotation(p.find('rotation'))
                for child in self.subparts[p.get('partName')]:
                    local = vector(child.find('position')) - center
                    position = pos + rot @ (scale*local)
                    size = scale * vector(child.find('scale'))
                    mass, volume = self.mass_volume(child, abs(np.prod(size, dtype=F)))
                    positions.append(position)
                    masses.append(mass)
                    volumes.append(volume)
                    ids.append(i)
            else:
                mass, volume = self.mass_volume(p, abs(np.prod(scale, dtype=F)))
                positions.append(pos)
                masses.append(mass)
                volumes.append(volume)
                ids.append(i)
        return Rows(np.array(ids), np.array(positions, dtype=F),
                    np.array(masses, dtype=F), np.array(volumes, dtype=F))


def curve(y, volumes):
    bins = []
    for i in np.argsort(y, kind='stable'):
        p, v = y[i], volumes[i]
        if v <= 0:
            continue
        if bins and abs(bins[-1][0]-p) < F(.001):
            bins[-1][1] = F(bins[-1][1]+v)
        else:
            bins.append([p, v])
    h, v = np.array(bins, dtype=F).T
    # The true bottom is included by the game. All calibration keys are
    # above the first keyed part origin, so the initial interval is unused.
    return h, np.cumsum(v, dtype=F)


def summarize(rows):
    pos, m, v = rows.positions.astype(float), rows.masses, rows.volumes
    y, cv = curve(pos[:, 1].astype(F), v)
    mass = float(np.cumsum(m, dtype=F)[-1])
    volume = float(np.cumsum(v, dtype=F)[-1])
    ratio = F(mass / volume)
    water = float(np.interp(ratio, cv / F(volume), y))
    cm = np.average(pos, weights=m.astype(float), axis=0)
    cb = np.average(pos, weights=v.astype(float), axis=0)
    return {'mass_t': mass, 'waterline_y_m': water, 'total_volume_m3': volume,
            'volume_at_design_m3': float(np.interp(WATERLINE, y, cv)),
            'mass_center_m': cm.tolist(), 'buoyancy_center_m': cb.tolist(),
            'mass_minus_buoyancy_m': (cm-cb).tolist()}


if __name__ == '__main__':
    hydro = Hydro()
    files = [BASE, D.parent/'Grozovoi_V51/input_user_V50.na', D.parent/'Grozovoi_V37/Grozovoi_V37.na']
    for fn in files:
        try:
            data = hydro.rows(read(fn)[2])
        except KeyError as error:
            print(fn.name, 'No data for archived type', error)
        else:
            print(fn.name, summarize(data))
