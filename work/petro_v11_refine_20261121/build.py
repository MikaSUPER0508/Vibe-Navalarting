from model import *
from floor_edit import build_floors
from waves import wave_edit
from rail_edit import upper_rails, main_deck_rails
from anchor_edit import build_anchor


def main():
    sources=json.loads((D/'sources.json').read_text('utf8'))
    assert sha(D/'input.na')==sources['ship']['sha256']
    assert sha(D/'altfatter_reference.na')==sources['altfater']['sha256']
    assert sha(sources['historical_obj']['path'])==sources['historical_obj']['sha256']
    edit=Edit()
    floors,bodies,plans=build_floors(edit)
    waves=wave_edit(edit)
    upper=upper_rails(edit,plans,bodies)
    main=main_deck_rails(edit)
    anchor=build_anchor(edit)
    report=edit.finish(D/'candidate.na')
    report.update(sources=sources,floors=floors,superstructure_bodies=bodies,waves=waves,
                  upper_rails=upper,main_deck_rails=main,anchor=anchor,
                  game_runtime_test=False)
    (D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    print('source -> result',report['previous_count'],report['updated_count'],
          'removed/changed/added',len(edit.removed),len(edit.changed),len(edit.added))
    print('hash',report['candidate_sha256'])


if __name__=='__main__':
    main()
