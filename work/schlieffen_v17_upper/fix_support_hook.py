from pathlib import Path
w=Path(__file__).parent
p=w/"model17.py";s=p.read_text(encoding="utf8")
s=s.replace('''        return self.slab(name,a+ring,b+ring,color,role=role,armor=armor)
''','''        i=self.slab(name,a+ring,b+ring,color,role=role,armor=armor)
        if role.endswith(("斜承托","翼台支柱")):
            self.plan.setdefault("brace_anchors",[]).append(
                dict(id=i,a=a.tolist(),b=b.tolist(),width=width,depth=depth))
        return i
''')
p.write_text(s,encoding="utf8")
p=w/"build17.py";s=p.read_text(encoding="utf8")
s=s.replace('from rail17 import ship_rails,platform_rails','from rail17 import ship_rails,platform_rails\nfrom support17 import weld_braces')
s=s.replace('    print("stacks",e.count(),flush=True)','    weld_braces(e)\n    print("stacks",e.count(),flush=True)')
p.write_text(s,encoding="utf8")

