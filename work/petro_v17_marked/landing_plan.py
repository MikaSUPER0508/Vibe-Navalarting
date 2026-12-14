from build17 import *
_,es=load(D/'candidate.na')
for i in [16916,16917,16922,16925,16927,16929,16930]:
 print(i,footprint(es[i]).wkt)

