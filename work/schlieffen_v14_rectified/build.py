import argparse

from stage import Revision14
from bow_rect import build_bow
from bow_liner import bow_liner
from stern_lane import build_stern
from fairlead_tip import construct_tip
from yellow_join import rebuild_yellow


def make(args):
    e=Revision14()
    openings=build_bow(e,args.source)
    for op,q in zip(openings,e.plan["bow"]):
        q["liner"],q["before_liner"]=bow_liner(e,op,args.inset,args.taper)
    print("bow",e.count(),flush=True)
    openings.append(build_stern(e,args.fair))
    print("stern",e.count(),flush=True)
    rebuild_yellow(e)
    print("yellow",e.count(),flush=True)
    construct_tip(e,args.tip)
    print("fairlead",e.count(),len(e.plan["fairlead"]["ids"]),flush=True)
    e.plan["openings"]=openings
    return e


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=float,default=.93)
    parser.add_argument("--inset",type=float,default=.24)
    parser.add_argument("--taper",type=float,default=.33)
    parser.add_argument("--fair",type=float,default=.68)
    parser.add_argument("--tip",type=int,default=0)
    parser.add_argument("--write",action="store_true")
    values=parser.parse_args()
    edit=make(values)
    if values.write:
        edit.write()

