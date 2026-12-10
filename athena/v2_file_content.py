"""Bounded read-only extraction from Office XML; never opens Office or runs macros."""
import re
import zipfile
from xml.etree import ElementTree as ET
OFFICE_EXT={".docx",".pptx",".xlsx"}

def extract(path):
    suffix=path.suffix.lower()
    if path.stat().st_size>30_000_000:raise ValueError("Office file too large")
    with zipfile.ZipFile(path) as z:
        entries=z.infolist()
        if len(entries)>10000:raise ValueError("Too many archive entries")
        def wanted(name):
            if suffix==".docx":return name=="word/document.xml"
            if suffix==".pptx":return bool(re.fullmatch(r"ppt/slides/slide[0-9]+\.xml",name))
            return name=="xl/sharedStrings.xml" or bool(re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml",name))
        parts=[x for x in entries if wanted(x.filename)]
        if not parts or len(parts)>100 or any(x.file_size>2_000_000 for x in parts) or sum(x.file_size for x in parts)>12_000_000:
            raise ValueError("Unsupported or oversized Office content")
        parts.sort(key=lambda x:(re.sub(r"\d+","",x.filename),int(re.search(r"\d+",x.filename).group()) if re.search(r"\d+",x.filename) else 0))
        out=[]
        for info in parts:
            raw=z.read(info)
            if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():raise ValueError("Unsupported XML")
            root=ET.fromstring(raw)
            if suffix==".docx":
                ns="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                out.extend("".join(n.text or "" for n in p.iter(ns+"t")) for p in root.iter(ns+"p"))
            elif suffix==".pptx":
                ns="{http://schemas.openxmlformats.org/drawingml/2006/main}"
                out.extend("".join(n.text or "" for n in p.iter(ns+"t")) for p in root.iter(ns+"p"))
            else:
                ns="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
                out.extend(n.text or "" for n in root.iter(ns+"t"))
                out.extend(c.findtext(ns+"v","") for c in root.iter(ns+"c") if c.get("t","n")=="n")
        return "\n".join(x for x in out if x)
