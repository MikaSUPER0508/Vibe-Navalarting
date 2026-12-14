from info import *
o=Revision(K.parent/'schlieffen_v47/Schlieffen_V47.na').parts
diff=[i for i in p if i in o and color(p[i])!=color(o[i])]
def show(i):
 u=p[i];v=verts(u) if u.get('id')=='701' else xyz(u)[None,:]
 print(i,u.get('id'),color(u),*v.min(0).round(4),*v.max(0).round(4))
if __name__=='__main__':
 print(len(p),len(o),len(p.keys()&o.keys()),len(diff),Counter((color(o[i]),color(p[i]),round(float(xyz(p[i])[1]),1)) for i in diff).most_common(25))
 for i in diff:
  if color(p[i])=='FF0000':show(i);print('old',color(o[i]))
 for i in p.keys()-o.keys():
  if color(p[i])=='FF0000':show(i)
 print('new',Counter(u.get('id') for i,u in p.items() if i not in o).most_common(12))
 print('group',[(k,len(v)) for k,v in r.group.items()])
