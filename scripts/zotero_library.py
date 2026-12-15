"""Sync reading lists via Zotero 10 local API. No SQLite access."""
import argparse, hashlib, html, json, os, re, sys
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
        if self.store.exists():
            import win32crypt
            self.key = win32crypt.CryptUnprotectData(self.store.read_bytes(),None,None,None,0)[1].decode()

    def authorize(self):
        response = self.http.post(BASE+'local/authorize',json={'appName':'Academic Workflow (Codex)'},timeout=300)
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


def match(z, d):
    options = {}
    for query in filter(None,[doi(d),d['title']]):
        for item in z.get('items/top',q=query,qmode='everything'):
            old = item['data']
            if doi(d) and doi(d)==doi(old) or identity(d)==identity(old):
                if doi(d) and doi(old) and doi(d)!=doi(old):
                    raise ValueError('Check conflicting DOI for '+d['title'])
                options[item['key']]=item
    if len(options)>1:
        raise ValueError('Check duplicate records: '+str(list(options)))
    return next(iter(options.values()),None)


def pdfs(z,children):
    return [(a['key'],z.file(a['key'])) for a in children if a['data'].get('contentType')=='application/pdf']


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
    if source:
        z.upload(key,children,source)
        children=z.get(f'items/{key}/children')
    paths = pdfs(z,children)
    available = any(path for _,path in paths)
    if read and not available:
        raise ValueError('Missing local PDF: '+key)
    if read:
        marker = 'AI 精读 · '+project
        body = '<h2>'+html.escape(marker)+'</h2>'+''.join('<p>'+html.escape(line)+'</p>' for line in note.splitlines() if line.strip())
        own = [a for a in children if a['data']['itemType']=='note' and any(t['tag']==marker for t in a['data']['tags'])]
        if not own:
            z.create('items',dict(itemType='note',parentItem=key,note=body,tags=[{'tag':marker}]))
        elif not any(note.replace('\n','') in html.unescape(re.sub('<[^>]+>','',a['data']['note'])).replace('\n','') for a in own):
            print('Preserved edited AI note, review changes manually: '+key,file=sys.stderr)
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
