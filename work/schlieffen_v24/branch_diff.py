from pathlib import Path
import xml.etree.ElementTree as ET, hashlib, json
base=Path('work/schlieffen_v24')
files={
 'base':'input_V23.na','live':'live_V23_e57be156349b.na','bow':'bow/bow.na','upper':'upper/upper.na','rails':'rails/branch.na','bulwark':'bulwark/branch.na','funnels':'funnels/funnels.na','stern':'stern/branch.na','gun_live':'gun_deck/branch_live.na','gun':'gun_deck/branch.na','crane':'crane/branch.na'}
def load(fn):
 p=base/fn
 if not p.exists(): return None
 tr=ET.parse(p); ship=tr.find('ship'); parts={int(x.get('instanceId')):x for x in ship.findall('part')}; groups={g.get('hotkey'):g for g in ship.findall('partGroups/group')}; return p,parts,groups
def sig(x): return ET.tostring(x,encoding='utf-8')
def ids(g): return set(int(i) for i in g.get('ids','').split(',') if i)
loaded={k:load(v) for k,v in files.items()}
for k,x in loaded.items():
 if not x: print(k,'MISSING'); continue
 p,parts,groups=x
 print(k,'parts',len(parts),'sha',hashlib.sha256(p.read_bytes()).hexdigest())
base_parts=loaded['base'][1]; live_parts=loaded['live'][1]
user_changed={i for i in base_parts.keys()&live_parts.keys() if sig(base_parts[i])!=sig(live_parts[i])}
user_added=live_parts.keys()-base_parts.keys(); user_removed=base_parts.keys()-live_parts.keys()
print('USER',{'changed':sorted(user_changed),'added':sorted(user_added),'removed':sorted(user_removed)})
for k,x in loaded.items():
 if k in ('base','live') or not x: continue
 p,parts,groups=x
 add=parts.keys()-base_parts.keys(); rem=base_parts.keys()-parts.keys(); ch={i for i in parts.keys()&base_parts.keys() if sig(parts[i])!=sig(base_parts[i])}
 print('BRANCH',k,'added',len(add),sorted(add)[:20],'removed',len(rem),sorted(rem)[:20],'changed',len(ch),sorted(ch)[:30], 'user_overlap',sorted((ch|add|rem)&(user_changed|user_added|user_removed)))
 # group changed hotkeys relative base
 for hk in sorted(set(groups)|set(loaded['base'][2])):
  a=ids(loaded['base'][2][hk]); b=ids(groups[hk])
  if a!=b:
   print(' GROUP',hk,'rm',len(a-b),'add',len(b-a),'rm_sample',sorted(a-b)[:8],'add_sample',sorted(b-a)[:8])
 # overlap with live modifications besides user ids
print('live group diffs')
for hk in sorted(set(loaded['base'][2])|set(loaded['live'][2])):
 a=ids(loaded['base'][2][hk]);b=ids(loaded['live'][2][hk])
 if a!=b: print(hk,'rm',sorted(a-b),'add',sorted(b-a))
