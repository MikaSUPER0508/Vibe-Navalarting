
from survey_v23 import *
from fair_v23 import lower_bow,fair_upper
from upper_v23 import superstructures

def main():
    assert A.digest(BASE)==A.digest(LIVE)
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT=BASE;S.OUT=D;S.MODEL=OUT
    s=S.Ship()
    for i in marks:
        s.parts[i].find('color').set('hex',prior[i].find('color').get('hex'))
        s.changed[i]='Restore the underlying hull colour'
    report={}
    report['lower_bow']=lower_bow(s)
    print('bow lower',[(k,len(v)) for k,v in report['lower_bow'].items()],flush=True)
    report['upper_bow']=fair_upper(s)
    print('bow upper',len(report['upper_bow']),flush=True)
    report['superstructures']=superstructures(s)
    print('added upper',[(k,len(v)) for k,v in report['superstructures'].items()],flush=True)
    s.finish()
    s.ship.set('description','Grozovoi V23 | faired bow, superstructure blank and twin raked funnels')
    A.ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    report.update(input=A.digest(BASE),output=A.digest(OUT),parts=len(s.parts),
                  added=s.added,changed=s.changed,removed=s.removed)
    (D/'Build.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('saved',len(s.parts),A.digest(OUT))
if __name__=='__main__':main()

