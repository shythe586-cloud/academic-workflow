"""Version selected manuscript files locally, independent of Git."""
from pathlib import Path
import argparse, datetime, difflib, hashlib, json, os, re, shutil, uuid
from scope import lines

root=Path.cwd().resolve()
hist=root/'.history'

def check(test,reason):
    if not test:
        raise SystemExit(reason)

def relative(value):
    path=(root/value).resolve()
    check(path.is_relative_to(root) and not path.is_relative_to(hist), '文件必须在当前论文目录内，不能指向历史目录')
    check(path.is_file(),f'请先核对文件 {value}')
    return path.relative_to(root).as_posix()

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()

def fresh():
    return datetime.datetime.now().strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]

def directory(key):
    check(re.fullmatch(r'\d{8}-\d{6}-[a-f0-9]{8}', key),'检查点编号无效')
    p=hist/key
    check(p.resolve()==p,'历史目录路径异常')
    return p

def snapshot(folder,files):
    folder.mkdir(parents=True)
    hashes={}
    for f in files:
        dest=folder/f
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(root/f,dest)
        hashes[f]=digest(dest)
        check(hashes[f]==digest(root/f),'文件正在变动，快照未完成')
    return hashes

def save(path,obj):
    with path.open('x',encoding='utf8') as out:
        json.dump(obj,out,ensure_ascii=False,indent=2)

def load(path):
    return json.loads(path.read_text(encoding='utf8'))

def start(label,files,stage=False):
    names=list(dict.fromkeys(relative(f) for f in files))
    check(names,'缺少目标文件')
    key=fresh()
    p=directory(key)
    before=snapshot(p/'before',names)
    save(p/'info.json',dict(label=label,stage=stage,before=before))
    return key

def finish(key):
    p=directory(key)
    meta=load(p/'info.json')
    check(not meta['stage'] and not (p/'after.json').exists(),'无法重复结束或修改阶段快照')
    names=list(meta['before'])
    check(all(relative(f)==f for f in names),'文件位置已改变')
    save(p/'after.json',snapshot(p/'after',names))

def compare(a,b):
    if digest(a)==digest(b):
        return
    if a.suffix.lower() in ('.docx','.md','.txt','.tex','.py','.bib','.csv','.json'):
        for line in difflib.unified_diff(lines(a),lines(b),n=1,lineterm=''):
            print(line)
    print('文件变动',a.name,digest(a)[:10],digest(b)[:10])

def process(args):
    key=args.key
    p=directory(key)
    meta=load(p/'info.json')
    names=list(dict.fromkeys(relative(v) for v in (args.files or meta['before'])))
    check(all(n in meta['before'] for n in names),'文件不属于这次快照')
    after=load(p/'after.json') if (p/'after.json').is_file() else {}
    for n in names:
        source=p/'before'/n
        check(source.resolve()==source and digest(source)==meta['before'][n],'快照校验失败')
    if args.action=='diff':
        for n in names:
            compare(p/'before'/n,(root if args.current or not after else p/'after')/n)
        return
    stage=args.action=='restore'
    check(stage==meta['stage'],'阶段用 restore，任务用 undo')
    current={n:digest(root/n) for n in names}
    if not stage:
        check(after,'任务未完成，请先比较当前文件')
        names=[n for n in names if after[n]!=meta['before'][n] and current[n]!=meta['before'][n]]
        check(all(current[n]==after[n] for n in names),'存在后续修改，已停止。用 diff --current 比较后局部恢复')
    expected=hashlib.sha256(json.dumps([key,current],sort_keys=True).encode()).hexdigest()[:20]
    print('目标',names,'预检值',expected)
    if not args.apply or not names:
        return
    check(not stage or args.expected==expected,'请按最新预检值恢复阶段')
    reverse=start('撤销恢复 '+key,names)
    print('反向检查点',reverse,flush=True)
    try:
        for n in names:
            dest=root/n
            tmp=directory(reverse)/('restore-'+uuid.uuid4().hex)
            shutil.copy2(p/'before'/n,tmp)
            check(digest(tmp)==meta['before'][n] and digest(dest)==current[n],'文件发生变化，停止恢复')
            os.replace(tmp,dest)
    finally:
        finish(reverse)

if __name__=='__main__':
    check(hist.resolve()==hist,'历史目录不能重定向')
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='action',required=True)
    subs.add_parser('list')
    for op in ['stage','begin']:
        sub=subs.add_parser(op)
        sub.add_argument('label')
        sub.add_argument('files',nargs='+')
    subs.add_parser('finish').add_argument('key')
    for op in ['undo','restore','diff']:
        sub=subs.add_parser(op)
        sub.add_argument('key')
        sub.add_argument('files',nargs='*')
        if op=='diff':
            sub.add_argument('--current',action='store_true')
        else:
            sub.add_argument('--apply',action='store_true')
            if op=='restore':
                sub.add_argument('--expected')
    a=parser.parse_args()
    if a.action=='list':
        for f in sorted(hist.glob('*/info.json'),reverse=True):
            meta=load(f)
            print(f.parent.name,'阶段' if meta['stage'] else '完成' if (f.parent/'after.json').exists() else '进行中',meta['label'])
    elif a.action in ('begin','stage'):
        print(start(a.label,a.files,a.action=='stage'))
    elif a.action=='finish':
        finish(a.key)
    else:
        process(a)
