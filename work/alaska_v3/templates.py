from pathlib import Path
import xml.etree.ElementTree as ET

from survey import D


def extract():
    folder=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"/"新建文件夹"
    candidates={}
    for path in sorted(folder.glob("*.na")):
        try:
            parts=ET.parse(path).findall("ship/part")
        except ET.ParseError:
            continue
        for p in parts:
            key=p.get("id")
            if key in {"192","249","302"} and key not in candidates:
                candidates[key]=(path.name,p)
    root=ET.Element("templates")
    for key,(file,part) in sorted(candidates.items()):
        for tag in ("position","rotation","scale","color","armor"):
            part.remove(part.find(tag))
        sub=ET.SubElement(root,"sample",source=file)
        sub.append(part)
    ET.indent(root)
    ET.ElementTree(root).write(D/"weapon_templates.xml",encoding="utf-8",xml_declaration=True)
    print(ET.tostring(root,encoding="unicode"))


if __name__=="__main__":
    extract()
