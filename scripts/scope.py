"""Read a section or nearby paragraphs without sending the whole paper to the model."""
import argparse
import re
import sys
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
NUMBER = re.compile(r'^(\d+(?:\.\d+)*)(?:[.、]?\s+|$)')

class Paragraphs(list):
    """Keep the original strings for diff, and heading levels for selection."""
    def __init__(self):
        super().__init__()
        self.levels = {}


def word_level(node):
    value = node.find(f'{W}pPr/{W}outlineLvl')
    if value is not None and value.get(W+'val','').isdigit():
        return int(value.get(W+'val')) + 1
    return None


def word_lines(z):
    result = Paragraphs()
    styles = {}
    if 'word/styles.xml' in z.namelist():
        for style in ET.fromstring(z.read('word/styles.xml')).iter(W+'style'):
            name = style.find(W+'name')
            label = name.get(W+'val','') if name is not None else ''
            match = re.fullmatch(r'(?:heading|标题)\s*([1-9])', label, re.I)
            level = word_level(style) or (int(match[1]) if match else None)
            if level:
                styles[style.get(W+'styleId')] = level
    for p in ET.fromstring(z.read('word/document.xml')).iter(W+'p'):
        style = p.find(f'{W}pPr/{W}pStyle')
        key = style.get(W+'val','') if style is not None else ''
        match = re.fullmatch(r'(?:heading|标题)\s*([1-9])', key, re.I)
        level = word_level(p) or styles.get(key) or (int(match[1]) if match else None)
        if level and level <= 9:
            result.levels[len(result)] = level
        result.append(''.join(t.text or '' for t in p.iter(W+'t')))
    return result


def lines(path):
    if path.suffix.lower() != '.docx':
        return path.read_text(encoding='utf-8-sig').splitlines()
    with ZipFile(path) as z:
        return word_lines(z)


def headings(data,section):
    levels = getattr(data, 'levels', {})
    marked, plain = [], []
    fence = None
    for i, line in enumerate(data):
        if i in levels:
            marked.append((i,levels[i],line.strip()))
            continue
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
            continue
        if fence:
            continue
        md = re.match(r'^ {0,3}(#{1,6})\s+(.+)$', line)
        if md:
            marked.append((i, len(md[1]), md[2].strip()))
        elif (m := NUMBER.match(line.strip())):
            title = line.strip()[m.end():]
            if not title or len(title)>55 or re.search(r'[。！？；，]',title):
                continue
            if re.match(r'(?:小时|分钟|毫秒|秒|天|名|位|人|个|次|份|组|年|月|分贝|千克|厘米|米|%|％|(?:ms|s|kg|Hz|dB|cm|h)\b)',title):
                continue
            plain.append((i,m[1].count('.')+1,line.strip()))
    if any((m:=NUMBER.match(t)) and m[1]==section for _,_,t in marked):
        return marked
    print('提示：按编号估计无样式章节边界，请核对起止位置。', file=sys.stderr)
    return sorted(marked+plain)

def select(data, term, section, around):
    if section:
        hits = headings(data,section)
        (start,level), = [(i,l) for i,l,title in hits if (m:=NUMBER.match(title)) and m[1]==section]
        current = tuple(map(int,section.split('.')))
        end = len(data)
        for i,l,title in hits:
            if i<=start:
                continue
            m = NUMBER.match(title)
            if m:
                number = tuple(map(int,m[1].split('.')))
                if number[:len(current)]==current or number<current:
                    continue
                if len(number)>len(current) and l>level:
                    continue
            elif l>level:
                continue
            end=i
            break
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
