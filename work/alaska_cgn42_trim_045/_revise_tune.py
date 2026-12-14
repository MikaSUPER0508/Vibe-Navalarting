from pathlib import Path
p=Path(__file__).with_name('tune.py')
s=p.read_text(encoding='utf-8')
s=s.replace("WATER = .45","WATER = .45\nDATUM_MARGIN = .1")
s=s.replace("needed=candidate-base['volume_at_target_m3']","needed=candidate+DATUM_MARGIN-base['volume_at_target_m3']")
s=s.replace("def main():",'''def set_waterline_datum(parts):
    moved = []
    for i,p in parts.items():
        position = p.find('position')
        before = float(position.get('y'))
        if p.get('id')!='701' or abs(before-.4289303)>1e-7:
            continue
        delta = np.array([0.,WATER-before,0.])
        compensation = (delta @ native.rotation(p.find('rotation'))) / hyd.xml_xyz(p.find('scale'))
        position.set('y',native.fmt(WATER,10))
        data=p.find('vertexData')
        for k,v in zip(native.PRE,local_vertices(p)-compensation):
            for axis,x in zip('xyz',v):
                data.set(k+axis,native.fmt(x,10))
        moved.append(i)
    assert len(moved)==30
    return moved


def main():''')
s=s.replace('    tune=apply_tune(ship,parts,spec)','    tune=apply_tune(ship,parts,spec)\n    tune[\'datum_ids\']=set_waterline_datum(parts)')
p.write_text(s,encoding='utf8')
