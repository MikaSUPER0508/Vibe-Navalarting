from build import *
import build
for i in BRIDGE_BODY+WINDOWS:
    v=mesh(i)
    print(i,ng.volume(v,ng.F),ng.convex_error(v,ng.F))
def check(e,v):
    print(e.get('instanceId'), 'after', ng.volume(v,ng.F),ng.convex_error(v,ng.F))
build.set_world_vertices=check
build.modify_bridge()
