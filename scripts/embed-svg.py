"""Add an SVG to one existing inline PNG in a DOCX. Keep the PNG fallback."""
import argparse
import hashlib
import posixpath
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from lxml import etree as ET

DRAWING = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
SVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
URI = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"


def embed(source, fallback, vector, output):
    png = fallback.read_bytes()
    svg = vector.read_bytes()
    if not png.startswith(b"\x89PNG\r\n\x1a\n") or ET.fromstring(svg).tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("Supply an actual PNG and a standalone SVG.")
    if re.search(rb'<(?:script|foreignObject)\b|\bhref\s*=\s*["\'](?!#|data:image/)', svg, re.I):
        raise ValueError("Only embed self-contained static diagrams.")
    with ZipFile(source) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    relpath = "word/_rels/document.xml.rels"
    docpath = "word/document.xml"
    typespath = "[Content_Types].xml"
    rels, doc, types = (ET.fromstring(parts[n]) for n in (relpath, docpath, typespath))
    ids = set()
    for rel in rels:
        if rel.get("Type") == REL + "/image" and rel.get("TargetMode") != "External":
            member = posixpath.normpath(posixpath.join("word", rel.get("Target"))).lstrip("/")
            if parts.get(member) == png:
                ids.add(rel.get("Id"))
    matches = [b for b in doc.iter(DRAWING + "blip") if b.get("{%s}embed" % REL) in ids]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching picture in the body, found {len(matches)}. No change.")
    blip = matches[0]
    if next(blip.iter("{%s}svgBlip" % SVG), None) is not None:
        raise ValueError("This picture already has a vector version.")
    digest = hashlib.sha256(svg).hexdigest()[:20]
    rid = "rIdFigure" + digest
    target = f"media/{digest}.svg"
    if any(r.get("Id") == rid for r in rels) or "word/" + target in parts:
        raise ValueError("SVG already present. No change.")
    if not any(t.get("Extension", "").lower() == "svg" for t in types):
        ET.SubElement(types, "{%s}Default" % ET.QName(types).namespace,
                      Extension="svg", ContentType="image/svg+xml")
    parts["word/" + target] = svg
    ET.SubElement(rels, "{%s}Relationship" % ET.QName(rels).namespace,
                  Id=rid, Target=target, Type=REL + "/image")
    extensions = blip.find(DRAWING + "extLst")
    if extensions is None:
        extensions = ET.SubElement(blip, DRAWING + "extLst")
    extension = ET.SubElement(extensions, DRAWING + "ext", uri=URI)
    ET.SubElement(extension, "{%s}svgBlip" % SVG, nsmap={"asvg": SVG}).set("{%s}embed" % REL, rid)
    for path, root in [(typespath, types), (docpath, doc), (relpath, rels)]:
        parts[path] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as z:
        for name, content in parts.items():
            z.writestr(name, content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("source", "fallback", "vector", "output"):
        parser.add_argument(field, type=Path)
    embed(**vars(parser.parse_args()))
