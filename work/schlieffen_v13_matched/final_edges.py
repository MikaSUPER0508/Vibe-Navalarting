from pathlib import Path
w=Path(__file__).parent
p=w/"counter.py";s=p.read_text(encoding="utf8")
s=s.replace('    mid=np.c_[xy,vertical(xy)]','    mid=np.c_[xy,vertical(xy)]\n    end_pairs=[0,len(p)-1,len(p),len(outer)-1]\n    mid[end_pairs]=.47*outer[end_pairs]+.53*seat[end_pairs]')
p.write_text(s,encoding="utf8")
p=w/"base.py";s=p.read_text(encoding="utf8")
s=s.replace('        for index, element in enumerate(list(self.ship)):','        for element in list(self.ship):')
s=s.replace('            members[g].append(i)','            members.setdefault(g,[]).append(i)')
s=s.replace('        for node in self.group_xml.findall("group"):', '''        group_names={node.get("name") for node in self.group_xml.findall("group")}
        for label in members.keys()-group_names:
            ET.SubElement(self.group_xml,"group",name=label,hotkey="0",primary=str(members[label][0]))
        for node in self.group_xml.findall("group"):''')
p.write_text(s,encoding="utf8")
p=w/"fairleads.py";s=p.read_text(encoding="utf8")
s=s.replace('    fitting=[]','    fitting=[]\n    group="导缆器"')
s=s.replace('edit.slab(RIM,q,r,paint','edit.slab(group,q,r,paint')
s=s.replace('deck_samples=xy.tolist(), source_size=scale.tolist(),','deck_samples=xy.tolist(), source_size=scale.tolist(), frame=frame.tolist(),')
p.write_text(s,encoding="utf8")

