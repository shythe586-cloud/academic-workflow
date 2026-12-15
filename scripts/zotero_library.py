"""Sync reading lists via Zotero 10 local API. No SQLite access."""
import argparse, hashlib, html, json, os, re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import url2pathname
from urllib.parse import urlsplit
import requests

BASE = 'http://127.0.0.1:23119/api/'
LIB = 'users/0/'
FOLDERS = ['01 候选文献', '02 核心精读', '03 待补全文']

class Zotero:
    def __init__(self):
        self.http = requests.Session()
        self.http.trust_env = False
        info = self.http.get(BASE, timeout=6)
        info.raise_for_status()
        sid = info.headers['Zotero-Server-ID']
        self.http.headers.update({'Zotero-Server-ID':sid,'Zotero-API-Version':'3'})
        self.store = Path(os.environ.get('LOCALAPPDATA',Path.home()))/'AcademicWorkflow'/(hashlib.sha256(sid.encode()).hexdigest()+'.dpapi')
        self.key = None
        if os.name == 'nt' and self.store.exists():
            import win32crypt
            self.key = win32crypt.CryptUnprotectData(self.store.read_bytes(),None,None,None,0)[1].decode()

    def authorize(self):
        response = self.http.post(BASE+'local/authorize',json={'appName':'Academic Workflow'},timeout=300)
        response.raise_for_status()
        auth = response.json()
        if auth.get('remember'):
            self.key = auth['key']
            if os.name == 'nt':
                import win32crypt
                self.store.parent.mkdir(exist_ok=True,parents=True)
                self.store.write_bytes(win32crypt.CryptProtectData(self.key.encode(),'Zotero Academic Workflow',None,None,None,0))
        return auth['key']

    def get(self, path, **params):
        r = self.http.get(BASE+LIB+path, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def write(self, path, data, version=None, form=False):
        headers = {'Zotero-API-Key':self.key or self.authorize()}
        if version is not None:
            headers['If-Unmodified-Since-Version'] = str(version)
        if form:
            headers['If-None-Match'] = '*'
        r = self.http.request('PATCH' if version is not None else 'POST', BASE+LIB+path,
                              headers=headers, timeout=55, **({'data':data} if form else {'json':data}))
        if r.status_code == 401 and self.key:
            self.key = None
            headers['Zotero-API-Key'] = self.authorize()
            r = self.http.request(r.request.method, BASE+LIB+path,headers=headers,timeout=55,
                                  **({'data':data} if form else {'json':data}))
        if not r.ok:
            raise ValueError(f'{path} returned {r.status_code}: {r.text[:220]}')
        if not r.content:
            return
        result = r.json()
        if result.get('failed'):
            raise ValueError(result['failed'])
        return result

    def create(self, path, data):
        return self.write(path,[data])['successful']['0']['key']

    def folders(self, project, create=False):
        all_folders = self.get('collections')
        def locate(name, parent=False):
            matches = [c['key'] for c in all_folders if c['data']['name']==name and c['data']['parentCollection']==parent]
            if len(matches)>1:
                raise ValueError('Ambiguous collection: '+name)
            if matches:
                return matches[0]
            if create:
                return self.create('collections',{'name':name,'parentCollection':parent})
            return None
        root = locate(project)
        if not root:
            raise ValueError('No collection: '+project)
        return [locate(n,root) for n in FOLDERS]

    def file(self, key):
        r = self.http.get(BASE+LIB+f'items/{key}/file/view/url',timeout=8,allow_redirects=False)
        if r.status_code==404:
            return None
        r.raise_for_status()
        uri = urlsplit(r.text.strip().strip('"'))
        if uri.scheme!='file' or uri.netloc:
            raise ValueError('Expected local file URL')
        path = Path(url2pathname(uri.path))
        return path if path.is_file() else None

    def upload(self, parent, children, pdf):
        raw = pdf.read_bytes()
        md5 = hashlib.md5(raw).hexdigest()
        filename = pdf.name
        key = None
        for a in children:
            d = a['data']
            if d['itemType']!='attachment' or d.get('contentType')!='application/pdf':
                continue
            path = self.file(a['key'])
            if path and hashlib.md5(path.read_bytes()).hexdigest()==md5:
                return a['key']
            if d.get('filename')==filename:
                if path or d.get('md5') or d.get('linkMode')!='imported_file':
                    raise ValueError('Different or unsynced PDF with same name: '+filename)
                key = a['key']
        if not key:
            key = self.create('items',dict(itemType='attachment',parentItem=parent,linkMode='imported_file',
                                        title='全文 PDF',contentType='application/pdf',filename=filename))
        endpoint = 'items/'+key+'/file'
        info = self.write(endpoint,dict(md5=md5,filename=filename,filesize=len(raw),mtime=int(pdf.stat().st_mtime*1000)),form=True)
        if not info.get('exists'):
            url = urlsplit(info['url'])
            if not url.path.startswith('/api/local/uploads/'):
                raise ValueError('Unexpected upload target')
            r = self.http.post('http://127.0.0.1:23119'+url.path,data=raw,timeout=90,allow_redirects=False,
                               headers={'Content-Type':info['contentType']})
            if r.status_code!=201:
                raise ValueError('Upload failed: '+str(r.status_code))
            self.write(endpoint,{'upload':info['uploadKey']},form=True)
        path = self.file(key)
        if not path or path.read_bytes()!=raw:
            raise ValueError('File verification failed: '+filename)
        return key

def doi(record):
    return re.sub(r'^(?:https?://(?:dx\.)?doi.org/|doi:\s*)','',record.get('DOI','').strip().lower())


def identity(d):
    year = re.search(r'\b(?:19|20)\d{2}',str(d.get('date','')))
    return re.sub(r'\W','',d.get('title','').casefold()), year[0] if year else ''


def norm(s):
    return re.sub(r'\W', '', (s or '').casefold())


def authors(d):
    names = (norm(c.get('name') or (c.get('lastName','') + c.get('firstName','')))
             for c in d.get('creators', []) if c.get('creatorType', 'author') == 'author')
    return tuple(filter(None,names))


def pages(d):
    return re.sub(r'\s+', '', re.sub('[–—−]', '-', d.get('pages') or '')).casefold()


def book_match(a, b):
    """Different editions stay separate, ambiguous metadata needs review."""

    def isbns(d):
        return {re.sub('[^0-9X]', '', token.upper()) for token in
                re.findall(r'(?<!\d)(?:97[89][ -]?)?(?:\d[ -]?){9}[\dXx](?!\d)', d.get('ISBN','') or '')}

    if a.get('itemType') != b.get('itemType'):
        return False
    left, right = isbns(a), isbns(b)
    shared = bool(left & right)
    fields = [(authors(a), authors(b))]
    fields.extend((norm(a.get(k)), norm(b.get(k))) for k in ('publisher','edition','volume','bookTitle'))
    if a.get('itemType') == 'bookSection':
        if pages(a) and pages(b) and pages(a)!=pages(b):
            raise ValueError('Check chapter page ranges: '+a['title'])
        if not (doi(a) and doi(a)==doi(b)) and not (pages(a) and pages(a)==pages(b)):
            raise ValueError('Need matching chapter pages or DOI: '+a['title'])
    if (left and right and not shared) or any(x and y and x != y for x,y in fields):
        if shared or (doi(a) and doi(a)==doi(b)):
            raise ValueError('Conflicting edition metadata: '+a['title'])
        return False
    if (doi(a) and doi(a)==doi(b)) or shared or all(x and x==y for x,y in fields[:3]):
        return True
    raise ValueError('Check author, publisher, edition or ISBN before reusing: '+a['title'])


def verify_candidate(a,b):
    """Title and year alone never authorize attaching a PDF or notes."""
    same_doi = bool(doi(a) and doi(a)==doi(b))
    if a.get('itemType') != b.get('itemType'):
        raise ValueError('Check conflicting item types: '+a['title'])
    if a.get('itemType') in {'book','bookSection'}:
        return book_match(a,b)
    fields = [(authors(a),authors(b)), (pages(a),pages(b))]
    fields.extend((norm(a.get(k)),norm(b.get(k))) for k in
                  ('publicationTitle','proceedingsTitle','university','volume','issue','articleNumber'))
    if any(x and y and x!=y for x,y in fields):
        raise ValueError('Check conflicting authors, source or pagination: '+a['title'])
    if same_doi:
        return True
    venue = any(x and x==y for x,y in fields[2:5])
    if not (authors(a) and authors(a)==authors(b) and venue):
        raise ValueError('Ambiguous title/year, verify authors and source: '+a['title'])
    return True


def match(z, d):
    options = {}
    for query in filter(None,[doi(d),d['title']]):
        for item in z.get('items/top',q=query,qmode='everything'):
            old = item['data']
            if doi(d) and doi(d)==doi(old) or identity(d)==identity(old):
                if doi(d) and doi(old) and doi(d)!=doi(old):
                    raise ValueError('Check conflicting DOI for '+d['title'])
                if verify_candidate(d,old):
                    options[item['key']]=item
    if len(options)>1:
        raise ValueError('Check duplicate records: '+str(list(options)))
    return next(iter(options.values()),None)


def pdfs(z,children):
    return [(a['key'],z.file(a['key'])) for a in children if a['data'].get('contentType')=='application/pdf']


class NoteText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        if tag in {'p','div','li','br','h2','blockquote','tr','td'}:
            self.chunks.append('\n')

    def handle_endtag(self, tag):
        self.handle_starttag(tag, ())

    def handle_data(self, data):
        self.chunks.append(data)


def paragraphs(markup,marker):
    parser = NoteText()
    parser.feed(markup)
    parser.close()
    text = [' '.join(s.split()) for s in ''.join(parser.chunks).splitlines() if s.strip()]
    return text[1:] if text and text[0]==marker else text


def check_note(children,marker,body,key):
    own = [a for a in children if a['data']['itemType']=='note' and
           any(t['tag']==marker for t in a['data'].get('tags',[]))]
    if len(own)>1 or (own and paragraphs(own[0]['data']['note'],marker)!=paragraphs(body,marker)):
        raise ValueError('NOTE_CONFLICT: '+key+' 已有精读笔记与输入不一致或存在多份，原笔记保留，请核对')
    return bool(own)


def sync(z, folders, project, row, root):
    candidate, core, pending = folders
    d = row['data'].copy()
    if not d['title'].strip() or not (doi(d) or identity(d)[1]):
        raise ValueError('Need title and DOI or year')
    if doi(d):
        d['DOI']=doi(d)
    source = (root/row['pdf']).resolve() if row.get('pdf') else None
    if source:
        with source.open('rb') as f:
            if b'%PDF-' not in f.read(1024):
                raise ValueError('Invalid PDF: '+source.name)
    note = row.get('note','').strip()
    read = row.get('read') is True
    if read and not note or note and not read:
        raise ValueError('Core requires read=true and a note')
    obj = match(z,d)
    if obj:
        key=obj['key']
    else:
        key=z.create('items',dict(d,collections=[candidate]))
    children=z.get(f'items/{key}/children')
    if read:
        marker = 'AI 精读 · '+project
        body = '<h2>'+html.escape(marker)+'</h2>'+''.join('<p>'+html.escape(line)+'</p>' for line in note.splitlines() if line.strip())
        check_note(children,marker,body,key)
    if source:
        z.upload(key,children,source)
        children=z.get(f'items/{key}/children')
    paths = pdfs(z,children)
    available = any(path for _,path in paths)
    if read and not available:
        raise ValueError('Missing local PDF: '+key)
    if read and not check_note(children,marker,body,key):
        z.create('items',dict(itemType='note',parentItem=key,note=body,tags=[{'tag':marker}]))
    current=z.get('items/'+key)
    old=current['data']
    cols=list(old['collections'])
    tags=list(old['tags'])
    for c in [candidate]+([core] if read else [])+([] if available else [pending]):
        if c not in cols:
            cols.append(c)
    if available and pending in cols:
        cols.remove(pending)
    for tag in row.get('tags',[]):
        if not any(t['tag']==tag for t in tags):
            tags.append({'tag':tag})
    if cols!=old['collections'] or tags!=old['tags']:
        z.write('items/'+key,{'collections':cols,'tags':tags},current['version'])
    print(key, 'reused' if obj else 'created',d['title'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['status','sync','list','read'])
    parser.add_argument('target',nargs='?',help='sync: JSON manifest, list: project name, read: item key')
    parser.add_argument('--pages',help='first-last, 1-based')
    args=parser.parse_args()
    if args.action!='status' and not args.target:
        parser.error('target required')
    z=Zotero()
    if args.action=='status':
        print('Zotero API ready. Remembered local authorization:',bool(z.key))
    elif args.action=='sync':
        path=Path(args.target).resolve()
        spec=json.loads(path.read_text(encoding='utf-8-sig'))
        project=spec['project'].strip()
        if not project or not spec['papers']:
            parser.error('Empty project or papers')
        folders=z.folders(project,True)
        for row in spec['papers']:
            sync(z,folders,project,row,path.parent)
    elif args.action=='list':
        items={}
        for label,folder in zip(FOLDERS,z.folders(args.target)):
            if not folder:
                continue
            for obj in z.get('collections/'+folder+'/items/top'):
                key=obj['key']
                d=obj['data']
                if key not in items:
                    children=z.get('items/'+key+'/children')
                    items[key]=dict(title=d.get('title'),doi=doi(d),abstract=d.get('abstractNote'),folders=[],pdfs=pdfs(z,children),
                                    notes=[a['key'] for a in children if a['data']['itemType']=='note'],tags=d['tags'])
                items[key]['folders'].append(label)
        print(json.dumps(items,default=str,ensure_ascii=False,indent=2))
    else:
        import pymupdf
        if not re.fullmatch('[A-Z0-9]{8}',args.target):
            parser.error('Invalid Zotero key')
        obj=z.get('items/'+args.target)['data']
        if obj['itemType']=='note':
            print(obj['note'])
            return
        if obj['itemType']=='attachment':
            file=z.file(args.target)
        else:
            children=z.get('items/'+args.target+'/children')
            files=[p for k,p in pdfs(z,children) if p]
            if len(files)!=1:
                parser.error('Select one downloaded PDF by its attachment key')
            file=files[0]
        if not file or file.suffix.lower()!='.pdf':
            parser.error('Local PDF required')
        with pymupdf.open(file) as doc:
            a,b=map(int,args.pages.split('-')) if args.pages else (1,len(doc))
            if not 1<=a<=b<=len(doc):
                parser.error('Invalid page interval')
            for i in range(a,b+1):
                print(f'--- PDF {i}/{len(doc)} ---',doc[i-1].get_text() or '[需核对页面图像]',sep='\n')

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
