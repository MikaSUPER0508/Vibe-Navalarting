from session import Fairing
from aft import match_stern
from bow import solid_nose
from pockets import rebuild_pockets

from supports import connect
from yellow import fair_yellow, lower_yellow


def main():
    edit=Fairing()
    print("Marked V11",len(edit.parts))
    fair_yellow(edit)
    lower_yellow(edit)
    print("Yellow",len(edit.new))
    solid_nose(edit)
    print("Bow",edit.plan["bow"]["removed_hull"],edit.plan["bow"]["solid_count"])
    match_stern(edit)
    print("Aft",len(edit.new))
    rebuild_pockets(edit)
    print("Pockets",[(x["name"],x["entrance_recess_extra_m"]) for x in edit.plan["pockets"]])
    connect(edit)
    print("Shaft supports",edit.plan["shaft_supports"])
    edit.write()
    print("Removed",len(edit.deleted),"added",len(edit.new))


if __name__=="__main__":
    main()