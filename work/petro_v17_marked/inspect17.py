from basis17 import *
cats={i:k for key in ('added','changed') for i,k in ((int(i),k) for i,k in b16[key].items())}
def props(i):
    e=current[i];typ=e.get('id')
    bb=bbox(e) if typ in ('0','701') else np.round(vec(e,'position'),3).tolist()
    return (i,typ,color(e),cats.get(i,note(i)),bb)
print('state',len(current),len(original),sha(D/'input.na'),sha(V16/'candidate.na'))
new=current.keys()-original.keys();old=original.keys()-current.keys()
print('new',len(new),'deleted',len(old),sorted(old)[:200])
geom=[i for i in current.keys()&original.keys() if not same_geometry(current[i],original[i])]
print('actual moved',len(geom), sorted(geom)[:130])
recolors=Counter((color(original[i]),color(current[i])) for i in current.keys()&original.keys() if color(original[i])!=color(current[i]))
print('recolors',recolors.most_common(40))
print('common colors',Counter(color(e) for e in current.values()).most_common(32))
for c, ids in marks.items():
    print(c,len(ids),'old same',sum(i in original and color(original[i])==c for i in ids))
    rows=[props(i) for i in ids]
    report_json('mark_'+c+'.json',rows)
    if c!='00FF00':
        for row in rows[:70]:print(row)
    else:
        for row in rows[:25]:print(row)
print('scope',sum(z[2] in ('FF0000','FFFF00','0000FF') for z in map(props,current.keys())))

