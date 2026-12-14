
from survey_v22 import *
from decks_v22 import bow_deck,stern_deck
from keel_v22 import refit_keel
import json

def main():
    assert A.digest(BASE)==A.digest(LIVE)
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT=BASE;S.OUT=D;S.MODEL=OUT
    s=S.Ship()
    for ids in marks.values():
        for i in ids:
            col=s.parts[i].find('color')
            col.set('hex',prior[i].find('color').get('hex'))
            s.changed[i]='Restore the material under the inspection paint'
    info={}
    info['stern_deck']=stern_deck(s)
    print('stern deck',len(info['stern_deck']['spans']),flush=True)
    info['bow_deck']=bow_deck(s)
    print('bow deck',{k:len(v) for k,v in info['bow_deck'].items()},flush=True)
    info['keel']=refit_keel(s)
    print('keel',{k:len(v) if isinstance(v,list) else v for k,v in info['keel'].items()},flush=True)
    s.finish()
    s.ship.set('description','Grozovoi V22 | broad deck construction and simplified lower stern')
    A.ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    info.update(input=A.digest(BASE),output=A.digest(OUT),parts=len(s.parts),
                changed=s.changed,removed=s.removed,added=s.added)
    (D/'Build.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    print('saved',len(s.parts),A.digest(OUT))

if __name__=='__main__':main()

