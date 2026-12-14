import argparse
from model17 import Model
from hull17 import hull_repair
from fittings17 import Deck,bow_fittings
from upper17 import build_upper
from stack17 import build_funnels
from weapons17 import armament
from rail17 import ship_rails,platform_rails
from support17 import weld_braces


def make(args):
    e=Model()
    hull_repair(e)
    print("red",e.count(),flush=True)
    deck=Deck(e)
    deck=bow_fittings(e,deck)
    print("fittings",e.count(),flush=True)
    build_upper(e)
    print("decks", e.count(),[(r["name"],len(r["parts"]),len(r["supports"])) for r in e.plan["platforms"]],
          "fallback",e.plan["platform_fallback"],flush=True)
    build_funnels(e)
    weld_braces(e)
    print("stacks",e.count(),flush=True)
    armament(e,deck)
    print("weapons",e.count(),flush=True)
    ship_rails(e,deck,args.ship)
    print("hull rails",e.count(),flush=True)
    platform_rails(e,args.platform)
    print("all",e.count(),flush=True)
    e.paint()
    return e


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--ship",type=float,default=10.35)
    p.add_argument("--platform",type=float,default=9.3)
    p.add_argument("--write",action="store_true")
    a=p.parse_args()
    e=make(a)
    if a.write:
        e.write()

