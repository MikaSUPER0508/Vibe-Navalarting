from copy import deepcopy
from tune import *
from bow_fair import fair_bow
from stern_name import add_name, verify_name, make_preview
from speed_check import fit_engine,calm_hud_speed

table=read_spec()
spec=table['parts']
tree,ship,parts=load(SOURCE)
remove_auxiliary(ship,parts)
bow=fair_bow(ship,parts)
name=add_name(ship,parts)
engine=fit_engine(ship,parts,spec)
tune=apply_tune(ship,parts,spec)
tune['datum_ids']=set_waterline_datum(parts)
print('engine',engine)
print('result',report(parts,spec))
print('speed',calm_hud_speed(parts,report(parts,spec)))
print('source exact',digest(LIVE)==digest(SOURCE))
print('name',verify_name(parts,name)['checked_parts'])
