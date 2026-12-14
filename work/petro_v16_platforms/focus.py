from verify16 import *
ys=B['floors'];f=next(s for s in ys if s['y']==8.5755)
shell=closed([footprint(e) for i,e in by.items() if tags.get(str(i))=='funnel_front_barrel'])
top=closed([flat_top(nb[i],8.5855) for i in f['finish']])
old=closed([flat_top(by[i],8.6255) for j,i in f['old_pairs']])
print('under funnel',shell.area,shell.intersection(old).area,shell.intersection(top).area,bounds_parts(shell.difference(top)))
print('pad area painted',f['restored_first_funnel_area'])

