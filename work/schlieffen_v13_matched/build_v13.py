import sys
from base import Revision13
from fore import fore_shell
from hawse_obj import physical_bowl
from counter import counter
from red import aft_columns, fore_columns
from fairleads import fairleads

def make(extra):
    edit=Revision13()
    pocket,grid=fore_shell(edit,extra)
    print("fore",edit.count(),flush=True)
    ops=physical_bowl(edit,pocket,grid)
    print("anchors",edit.count(),flush=True)
    ops.append(counter(edit))
    print("aft",edit.count(),flush=True)
    print("marked fore", fore_columns(edit), "marked aft", aft_columns(edit), "total", edit.count(),flush=True)
    fairleads(edit)
    print("all",edit.count(),flush=True)
    edit.plan["openings"]=ops
    return edit

if __name__=="__main__":
    make([float(x) for x in sys.argv[1:]]).write()

