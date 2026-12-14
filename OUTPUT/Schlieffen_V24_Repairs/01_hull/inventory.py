import collections, xml.etree.ElementTree as E
s=E.parse("OUTPUT/Schlieffen_V24_Repairs/input.na").find("ship")
P={int(p.get("instanceId")):p for p in s.findall("part")}
color=lambda p:p.find("color").get("hex")
print(len(P),collections.Counter(color(p) for p in P.values()).most_common(45))
for g in s.findall("partGroups/group"):
 ids=[int(i) for i in g.get("ids").split(",") if i and int(i) in P]
 counts=collections.Counter(color(P[i]) for i in ids)
 print(g.get("name"),len(ids),counts.most_common(9))
