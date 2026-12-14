from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from survey_v38 import D, V37, INPUT, MODEL, STOCK, Finish, basis, groups, ids, load, meshes, native, np, points, world, xml_xyz
from build_v34 import CATALOG
from walls_v37 import wall_anchor
from edges_v36 import surfaces
import hydro_v37 as hydro


class Revision(Finish):
    def __init__(self):
        self.tree,self.old=load(INPUT)
        self.ship=self.tree.find('ship');self.groups=groups(self.ship)
        self.stock=np.load(STOCK);self.mesh=meshes(self.old,self.stock)
        self.local={int(k):v.reshape(-1,3) for k,v in self.stock.items()}
        self.lo={k:v.min(0) for k,v in self.local.items()}
        self.hi={k:v.max(0) for k,v in self.local.items()}
        with CATALOG.open(encoding='utf-8-sig',newline='') as f:
            self.catalog={int(r['原版ID']):r for r in csv.DictReader(f)}
        self.added={};self.parts={};self.removed={};self.changed={};self.reason={}
        self.labels=defaultdict(list);self.history={};self.fittings=[]
        for stage in ('v34','v35','v37'):
            doc=json.loads((D.parent/f'alaska_{stage}'/'Build.json').read_text('utf-8'))
            assert isinstance(doc['added'],dict)
            for tag,r in doc['added'].items():
                i=int(tag)
                if i in self.old:
                    self.labels[r['label']].append(i);self.history[i]=r['source']
        self.v37=json.loads((V37/'Build.json').read_text('utf-8'))

    def drop(self, labels, reason):
        for name in labels:
            self.remove(self.labels[name],reason)

    def replace(self, key, code, center, size, frame, reason, color=None):
        assert self.old[key].get('ignorePhysics')=='true'
        color=color or self.old[key].find('color').get('hex')
        self.refit(key,center,size,frame,reason,color,code)
        self.fittings.append(dict(id=key,code=code,label=reason))

    def save(self, evidence):
        ship=self.ship
        for i,p in self.old.items():
            if i in self.removed:
                ship.remove(p)
            elif i in self.changed:
                j=list(ship).index(p);ship.remove(p);ship.insert(j,self.changed[i])
        for name,g in self.groups.items():
            before=ids(g);members=[i for i in before if i not in self.removed]
            if before!=members:
                g.set('ids',','.join(map(str,members)))
                if g.get('primary') is not None and int(g.get('primary')) in self.removed:
                    g.set('primary',str(members[0]))
        ship.set('description','Alaska | 68.81x OBJ | V3.8 corrected ventilation and simplified fittings')
        ET.indent(self.tree);self.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
        data=dict(before=len(self.old),parts=len(self.old)-len(self.removed),input_sha256=sha256(INPUT.read_bytes()).hexdigest(),
                  model_sha256=sha256(MODEL.read_bytes()).hexdigest(),removed=self.removed,changed=self.reason,
                  replacements=self.fittings,**evidence)
        (D/'Build.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        return data


def vents(b):
    expected=set(b.labels['Stock louver grille']+b.labels['Landing-step original stock grille'])
    result=[];t=points(b.stock['54']);lo,hi=t.min(0),t.max(0)
    local_back=(lo+hi)*.5;local_back[1]=hi[1]
    for i,p in b.old.items():
        if p.get('id')!='54':
            continue
        center=world(p,(lo+hi)*.5);is_aft=i in b.labels['Landing-step original stock grille']
        hint=np.array([0,0,-1]) if is_aft else np.array([np.sign(center[0]),0,0])
        hosts=(1324,) if is_aft else tuple(j for j in range(1464,1496) if j in b.mesh)
        face,n,host,_=wall_anchor(b,center,hosts,hint)
        frame=basis(n)[:,[0,2,1]]*[1,-1,1]
        scale=xml_xyz(p.find('scale'))
        start=face-frame@(local_back*scale)-n*.008
        old_normal=-native.rotation(p.find('rotation'))[:,1]
        b.transform(i,start,frame,scale,'Expose the louvered -Y face and seat its back against the bulkhead')
        result.append(dict(id=i,host=host,outward=n.tolist(),seat=face.tolist(),old_facing=float(old_normal@n)))
    assert expected=={v['id'] for v in result}
    b.drop(('Recessed ventilation grille backing','Landing-step vent recess'),'Seat the original single-piece air grille directly on the wall')
    return result


def lamps(b):
    directions={
        'Bridge wing navigation light recess':([0,0,1],(0,0,0),[.41,.18,.17]),
        'Aft walkway lamp housing':([0,0,-1],(0,0,0),[.385,.40,.18]),
        'Side deck weatherlight head':([0,-1,0],(0,-.01,0),[.20,.176,.092]),
        'Hangar approach lamp housing':([0,0,-1],(0,0,0),[.21,.21,.19]),
        'Flight deck step approach light':([0,0,-1],(0,0,0),[.19,.19,.18]),
    }
    for label,(n,slide,size) in directions.items():
        for i in b.labels[label]:
            old=points(b.mesh[i]);c=(old.max(0)+old.min(0))*.5+slide
            frame=basis(n) if n[1]==0 else np.array([[1,0,0],[0,0,-1],[0,1,0]])
            color=None
            if label=='Bridge wing navigation light recess':
                color='AC3630' if c[0]<0 else '4B8060'
                c+=np.array([0.,.012,.030])
            elif label=='Flight deck step approach light':
                color='4568B4'
            b.replace(i,1258,c,size,frame,'One-piece original hooded light',color)
    b.drop(('Bridge wing navigation light lens','Aft walkway lamp face','Side deck weatherlight lens',
            'Hangar approach lamp lens','Flight step approach light blue lens'),'Replace the small light layers with one original part')


def simplify_details(b):
    b.drop(('Pilot-house glazing frame','Pilot-house glazing mullion'),
           'Remove the narrow cube strips around each glazing panel')
    for label in ('Hangar external isolator box','Deckhouse recessed exchange box','UV equipment control box',
                  'UV service box with lip','Emergency panel housing'):
        for i in b.labels[label]:
            p=b.old[i];r=native.rotation(p.find('rotation'));verts=points(b.mesh[i]);v=verts@r
            c=r@((v.max(0)+v.min(0))*.5)
            b.replace(i,1247,c,np.ptp(v,axis=0),r,'One-piece original enclosure with lid')
    b.drop(('First-aid cross','Landing-step equipment socket','Fixed ladder steel wall shoe','Aft wall inset hinge and conduit box',
            'Hangar wall pipe mounting saddle','Aft service connection face block','Equipment locker top lid flange',
            'Existing equipment and hatch mounting foot','Hangar shutter end hinge plate','Hangar shutter hinge pin',
            'Hangar shutter frame latch','Service fitting wall clip','Wall service actuator enclosure'),
           'Remove small fabricated overlays around retained native fittings')
    for i in b.labels['Stock cylindrical wall service fitting']:
        p=b.old[i];v=points(b.mesh[i]);c=(v.min(0)+v.max(0))*.5
        hosts=(1481,) if c[1]>11.66 else tuple(range(1474,1482))
        face,n,_,_=wall_anchor(b,c,hosts,np.array([np.sign(c[0]),0,0]))
        move=-.017-((v-face)@n).min()
        b.transform(i,xml_xyz(p.find('position'))+n*move,native.rotation(p.find('rotation')),
                    xml_xyz(p.find('scale')),'Seat the existing cylinder directly on the wall')
    for i in b.labels['Four-square deckhouse equipment locker']+b.labels['Deckhouse end equipment locker']:
        p=b.old[i];pos=xml_xyz(p.find('position'));pos[1]-=.055
        b.transform(i,pos,native.rotation(p.find('rotation')),xml_xyz(p.find('scale')),'Seat original cabinet on the deck')
    b.drop(('Equipment locker plinth',),'Seat each self-supported cabinet directly on the deck')


def trim(b):
    hydro.MASS_TABLE=D/'MassPrefabs.json'
    p={i:b.changed.get(i,row) for i,row in b.old.items() if i not in b.removed}
    spec=hydro.prep_spec({q.get('id') for q in list(p.values())+list(b.old.values())})['parts']
    before=hydro.as_report(hydro.rows(b.old,spec,[]))
    k,pos,m,v=hydro.rows(p,spec,[])
    ok=set(ids(b.groups['Underwater hull']));index=np.flatnonzero([i in ok and p[i].get('id')=='701' and
                   int(p[i].find('armor').get('value'))>=13 for i in k])
    previous=np.array([int(p[k[j]].find('armor').get('value')) for j in index]);armor=previous.copy()
    moment=np.column_stack((np.ones(len(pos)),(pos[:,1]-2.4)/8,(pos[:,2]-before['center_buoyancy_m'][2])/75))
    target=np.array([12000.,0,0]);updated=m.copy()
    for _ in range(70):
        err=target-updated@moment
        steps=np.array([-2,-1,1,2])[:,None]
        vals=v[index]*(np.maximum(13,armor+steps).astype(np.float32)*np.float32(.008))
        errors=err-(vals-updated[index])[...,None]*moment[index]
        score=np.linalg.norm(errors,axis=2);d,j=np.unravel_index(score.argmin(),score.shape)
        if score[d,j]+1e-8>=np.linalg.norm(err):
            break
        armor[j]=max(13,armor[j]+steps[d,0]);updated[index[j]]=vals[d,j]
    best=(abs(float(np.cumsum(updated,dtype=np.float32)[-1])-12000.),None,None)
    for j in np.argsort(v[index])[:110]:
        l=index[j];old=updated[l]
        for delta in (-5,-3,-1,1,3,5):
            if armor[j]+delta<13: continue
            updated[l]=v[l]*hydro.density(armor[j]+delta)
            err=abs(float(np.cumsum(updated,dtype=np.float32)[-1])-12000.)
            if err<best[0]: best=(err,j,delta)
        updated[l]=old
    if best[1] is not None:
        armor[best[1]]+=best[2]
    for ii,a,c in zip(index,previous,armor):
        if a!=c:
            i=int(k[ii]);p[i]=b.touch(i,'Correct the small mass change from replacing decorative fittings')
            p[i].find('armor').set('value',str(c))
    after=hydro.as_report(hydro.rows(p,spec,[]))
    assert abs(after['mass_t']-12000.)<.018 and abs(after['static_waterline_y_m'])<.001
    assert np.linalg.norm(np.array(after['mass_minus_buoyancy_m'])[[0,2]])<.01
    return dict(before=before,after=after)


def build():
    b=Revision();grilles=vents(b);lamps(b);simplify_details(b)
    detail=trim(b);result=b.save(dict(grilles=grilles,hydro=detail,source=b.v37['source']))
    print(result['parts'],len(result['removed']),len(result['changed']))
    print(detail['after'])


if __name__=='__main__':
    build()
