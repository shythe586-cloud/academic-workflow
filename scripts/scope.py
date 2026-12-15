"""Read a section or nearby paragraphs without sending the whole paper to the model."""
import argparse
import re
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

def lines(path):
    if path.suffix.lower() != '.docx':
        return path.read_text(encoding='utf-8-sig').splitlines()
    with ZipFile(path) as z:
        doc = ET.fromstring(z.read('word/document.xml'))
    return [''.join(t.text or '' for t in p.iter() if t.tag.endswith('}t'))
            for p in doc.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')]

def select(data, term, section, around):
    if section:
        heading = re.compile(r'^(?:#+\s*)?(\d+(?:\.\d+)*)(?:\s|$)')
        hits = [(i,m[1]) for i,line in enumerate(data) if (m:=heading.match(line))]
        start, = [i for i,key in hits if key==section]
        end = next((i for i,key in hits if i>start and not key.startswith(section+'.')),len(data))
        return range(start,end)
    return sorted({j for i,s in enumerate(data) if term in s
                   for j in range(max(0,i-around),min(len(data),i+around+1))})

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('file',type=Path)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--find')
    group.add_argument('--section')
    ap.add_argument('--around',type=int,default=1)
    a=ap.parse_args()
    data=lines(a.file)
    try:
        selected=select(data,a.find,a.section,a.around)
    except ValueError:
        ap.error('章节未唯一定位，请用 --find 按标题查找')
    if not selected:
        ap.error('未找到目标')
    for i in selected:
        print(f'{i+1} {data[i]}')
