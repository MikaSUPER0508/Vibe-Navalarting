from outfit import *
out=K/'Schlieffen_V47.na'
assert len(r.additions)<=400
c=r.commit(out)
print('counts',len(c),len(r.additions),len(r.removed),{k:len(v) for k,v in tags.items()})
data=dict(tags=tags,landing=land,boats=boats,seats=seats,guards=[(i,a.tolist(),b.tolist()) for i,a,b in joins],src=str(SAVES/'Schlieffen_V46.na'))
(K/'record.json').write_text(json.dumps(data),encoding='utf8')
