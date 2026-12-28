"""Query the supplied catalog without requiring the game."""
import argparse
import json
from pathlib import Path

def query(root, text="", category=None, component=None, part_id=None, limit=20):
    root=Path(root).resolve()
    data=json.loads((root/"data/navalart_parts.json").read_text(encoding="utf-8-sig"))
    records=data["parts"]
    selected=[]
    for r in records:
        if part_id is not None and r.get("id")!=part_id: continue
        if category and r.get("category")!=category: continue
        if component and component not in r.get("components",[]): continue
        hay=" ".join(str(r.get(k,"")) for k in ("id","name_zh","name_en","description_zh","description_en","subcategory"))
        if text.casefold() not in hay.casefold(): continue
        model=r.get("model") or {}
        icon=(r.get("icon") or {}).get("file")
        selected.append(dict(id=r["id"],save_id=r.get("save_id"),name_zh=r.get("name_zh"),
            name_en=r.get("name_en"),category=r.get("category"),subcategory=r.get("subcategory"),
            components=r.get("components"),stats=r.get("stats"),model=model,
            icon=str(root/icon) if icon else None,flags=r.get("flags")))
    return dict(passed=bool(selected),total=len(records),matched=len(selected),
        returned=min(limit,len(selected)),items=selected[:limit],
        geometry_payload_included=(root/"geometry/geometry-index.json").is_file(),
        note="Catalog bounds may be raw mesh-local. If geometry is present, use parts_geometry.py and its index for actual supported meshes and transforms.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--search",default="")
    p.add_argument("--category")
    p.add_argument("--component")
    p.add_argument("--id",type=int)
    p.add_argument("--limit",type=int,default=20)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    if a.limit<1: p.error("limit must be positive")
    r=query(a.root,a.search,a.category,a.component,a.id,a.limit)
    text=json.dumps(r,ensure_ascii=False,indent=2)
    if a.out:a.out.write_text(text,encoding="utf8")
    else:print(text)
    return 0 if r["passed"] else 3

if __name__=="__main__":
    raise SystemExit(main())
