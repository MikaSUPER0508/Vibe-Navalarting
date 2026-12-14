exec(open('work/v30/regions.py').read().split('for y in [19.6')[0])
data=json.load(open('work/v24/components.json'))
for ids,dim,area,c,k in data:
 if (16<c[1]<23 and area>4 and c[2]>-4):
  print(k,len(ids),round(area,1),np.round(c,1),np.round(dim,1))
