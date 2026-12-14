from pathlib import Path
import hashlib,json,sys,importlib.util
import xml.etree.ElementTree as ET
import numpy as np
from v24_common import w,mesh,volume,F,fmt,PRE
start=w/'input_V23.na'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def signature(p):return (p.tag,tuple(sorted(p.attrib.items())),(p.text or '').strip(),tuple(signature(q) for q in p))
def inspect(path):
 tree=ET.parse(path);s=tree.find('ship');ls=s.findall('part');p={int(e.get('instanceId')):e for e in ls};assert len(p)==len(ls);gs={g.get('hotkey'):g for g in s.findall('partGroups/group')};return tree,s,p,gs
def member(g):return list(map(int,g.get('ids').split(',')))
def merge(branches,dest,working_base=start):
 tree,ship,parts,g=inspect(working_base);mem={k:member(o) for k,o in g.items()};summary={}
 for name,base,other in branches:
  _,_,p0,g0=inspect(base);_,_,p1,g1=inspect(other);assert set(g)==set(g0)==set(g1); removed=p0.keys()-p1.keys();added=p1.keys()-p0.keys();changed=[i for i in p0.keys()&p1.keys() if signature(p0[i])!=signature(p1[i])];
  for i in set(removed)|set(changed):
   if i not in parts or signature(parts[i])!=signature(p0[i]):raise ValueError((name,'simultaneous edits',i))
  for i in removed:del parts[i]
  for i in added:
   if i in parts:raise ValueError((name,'duplicate new',i))
  for i in sorted(changed):parts[i]=p1[i]
  for i in p1:
   if i in added:parts[i]=p1[i]
  for k in g:
   a=member(g0[k]);b=member(g1[k]);prior=set(a);rm=prior-set(b);mem[k]=[i for i in mem[k] if i not in rm];mem[k].extend(i for i in b if i not in prior and i not in mem[k]);
   if g0[k].get('primary')!=g1[k].get('primary'):g[k].set('primary',g1[k].get('primary'))
  summary[name]=dict(source=sha(base),branch=sha(other),removed=sorted(removed),added=sorted(added),changed=sorted(changed))
 for p in ship.findall('part'):ship.remove(p)
 ix=list(ship).index(ship.find('partGroups'))
 for j,p in enumerate(parts.values()):ship.insert(ix+j,p)
 for k,e in g.items():
  assert len(mem[k])==len(set(mem[k])) and set(mem[k])<=parts.keys() and int(e.get('primary')) in mem[k],k
  e.set('ids',','.join(map(str,mem[k])))
 ET.indent(tree,space='  ');tree.write(dest,encoding='utf-8');return summary
if __name__=='__main__':
 branches=[('bow',start,w/'bow/bow.na'),('stern',start,w/'stern/branch.na'),('upper',start,w/'upper/upper.na')]
 for name,baseline,filename in [('bulwark',w/'upper/upper.na',w/'bulwark/branch.na'),('rails',w/'upper/upper.na',w/'rails/branch.na'),('funnels',start,w/'funnels/funnels.na'),('crane',start,w/'crane/branch.na')]:
  if filename.exists():branches.append((name,baseline,filename))
 result=merge(branches,w/'assembled.na');(w/'changes.json').write_text(json.dumps(result,indent=2),'utf-8');print({k:[len(v[t]) for t in ('removed','added','changed')] for k,v in result.items()})
