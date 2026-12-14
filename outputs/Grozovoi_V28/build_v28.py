from survey_v28 import *
from funnels_v28 import funnels
from rails_v28 import rails
from paint_v28 import upper_paint,anchor_interior

def build():
    assert A.digest(BASE)==A.digest(LIVE)==SHA
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT=BASE;S.OUT=D;S.MODEL=OUT
    s=S.Ship()
    report={'upper_paint':upper_paint(s,groups[GROUP]),'anchor_paint':anchor_interior(s)}
    print('paint',len(report['upper_paint']['painted']),len(report['upper_paint']['color_panels']),
          len(report['anchor_paint']['pocket_panels']),flush=True)
    report['funnels']=funnels(s)
    report['rails']=rails(s)
    s.finish()
    s.ship.set('description','Grozovoi V28 | funnel bracing and baffles, dark hawse, camouflage and railings')
    ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    report.update(parts=len(s.parts),input_hash=SHA,output_hash=A.digest(OUT),
                  obj_hash=A.SOURCE_HASH,texture_hash=A.digest(SOURCE_TEX),
                  added=s.added,changed=s.changed)
    (D/'Build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('saved',len(s.parts),A.digest(OUT),flush=True)

if __name__=='__main__':
    build()
