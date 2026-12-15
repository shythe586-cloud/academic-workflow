"""Version selected manuscript files locally, independent of Git."""
from pathlib import Path
import argparse, ctypes, datetime, difflib, hashlib, json, os, re, shutil, sys, uuid
from scope import lines
from zipfile import ZipFile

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

def start(label,files,stage=False,reverse=False):
    names=list(dict.fromkeys(relative(f) for f in files))
    check(names,'缺少目标文件')
    key=fresh()
    p=directory(key)
    before=snapshot(p/'before',names)
    if not stage and not reverse:
        for n in names:
            work=p/'working'/n
            work.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p/'before'/n,work)
    save(p/'info.json',dict(label=label,stage=stage,before=before))
    return key

def receipt(p,n):
    prefix='word-' if n.lower().endswith('.docx') else 'output-'
    return p/(prefix+hashlib.sha256(n.encode()).hexdigest()+'.json')

def exchange(tmp,dest):
    """Keep the exact file displaced by the OS, even when a writer raced us."""
    if os.name=='nt':
        from ctypes import wintypes as w
        replace=ctypes.WinDLL('kernel32',use_last_error=True).ReplaceFileW
        replace.argtypes=[w.LPCWSTR,w.LPCWSTR,w.LPCWSTR,w.DWORD,w.LPVOID,w.LPVOID]
        replace.restype=w.BOOL
        backup=tmp.with_name('displaced-'+uuid.uuid4().hex+dest.suffix)
        if not replace(str(dest),str(tmp),str(backup),0,None,None):
            err=ctypes.get_last_error()
            if backup.exists() and not dest.exists():
                os.rename(backup,dest)
            raise ctypes.WinError(err)
        return backup
    if sys.platform.startswith('linux'):
        swap=getattr(ctypes.CDLL(None,use_errno=True),'renameat2',None)
        if swap is not None:
            if swap(-100,os.fsencode(tmp),-100,os.fsencode(dest),2):
                raise OSError(ctypes.get_errno(),'文件交换失败',str(dest))
            return tmp
    raise OSError('当前系统不支持保留被替换版本的交换操作，未写入')

def install(source,dest,folder,wanted,previous):
    check(dest.resolve()==dest and digest(dest)==previous, f'原稿已变化，请先比较 {dest.name}')
    tmp=folder/('restore-'+uuid.uuid4().hex)
    shutil.copy2(source,tmp)
    check(digest(tmp)==wanted and dest.resolve()==dest and digest(dest)==previous,
          f'文件发生变化，停止替换 {dest.name}')
    displaced=exchange(tmp,dest)
    if digest(displaced)!=previous:
        # A concurrent save landed after the last preflight. Keep both versions.
        if dest.is_file() and digest(dest)==wanted:
            rescue=folder/('rescue-'+uuid.uuid4().hex)
            shutil.copy2(displaced,rescue)
            if digest(rescue)==digest(displaced) and digest(dest)==wanted:
                replaced=exchange(rescue,dest)
                check(digest(replaced)==wanted,
                      f'检测到连续保存，停止处理。请核对 {dest}、{displaced} 和 {replaced}')
        raise SystemExit(f'写入时发现并发保存，已停止。请核对 {dest}，并发版本保存在 {displaced}')
    check(digest(dest)==wanted, f'写入后文件再次变动，请核对 {dest} 和 {displaced}')

def publish(key,value,word_only=False):
    p=directory(key)
    meta=load(p/'info.json')
    n=relative(value)
    check(not meta['stage'] and n in meta['before'] and not (p/'restoring.json').exists()
          and not (p/'after.json').exists(), '需使用未结束任务中的工作副本')
    check(not word_only or n.lower().endswith('.docx'),'publish-word 仅用于 Word')
    work=p/'working'/n
    check(work.is_file() and work.resolve()==work and not receipt(p,n).exists(),'请核对工作副本和发布记录')
    wanted=digest(work)
    if n.lower().endswith('.docx'):
        with ZipFile(work) as z:
            check('word/document.xml' in z.namelist() and z.testzip() is None, 'Word 工作副本损坏')
    install(work,root/n,p,wanted,meta['before'][n])
    save(receipt(p,n),dict(output=wanted))

def publish_word(key,value):
    publish(key,value,word_only=True)

def finish(key,expected=None):
    p=directory(key)
    meta=load(p/'info.json')
    check(not meta['stage'] and not (p/'after.json').exists(),'无法重复结束或修改阶段快照')
    names=list(meta['before'])
    check(all(relative(f)==f for f in names),'文件位置已改变')
    hashes=snapshot(p/'after',names)
    if expected is not None:
        check(hashes==expected,'恢复过程中有其他修改，请核对')
    for n in names:
        if hashes[n]!=meta['before'][n] and not verified_output(p,n,hashes[n]):
            print('含未核实的修改，局部撤销前先用 diff ID --published 核对归属',n)
    save(p/'after.json',hashes)

def verified_output(p,n,output):
    proof=receipt(p,n)
    return proof.is_file() and load(proof)['output']==output

def published_copy(p,n):
    """A finish snapshot can include another writer's edits."""
    for folder in ('working','after'):
        candidate=p/folder/n
        if (candidate.is_file() and candidate.resolve()==candidate
                and verified_output(p,n,digest(candidate))):
            return candidate
    raise SystemExit(f'{n} 无法核实发布版本，停止自动局部撤销。请核对原稿和独立修改记录')

def tracked_since(stage,n,initial,current):
    """A stage rewind may only traverse changes recorded by the publisher."""
    stage_time=(stage/'info.json').stat().st_mtime_ns
    last=initial
    for path in sorted(hist.glob('*/after.json'),key=lambda f:f.stat().st_mtime_ns):
        folder=path.parent
        if path.stat().st_mtime_ns<stage_time or (folder/'failed.json').exists() or not (folder/'info.json').is_file():
            continue
        previous=load(folder/'info.json')['before'].get(n)
        if previous is None:
            continue
        output=load(path).get(n)
        if previous==output:
            continue
        if previous!=last or not output or not verified_output(folder,n,output):
            return False
        last=output
    return current==last

def parts(path):
    with ZipFile(path) as z:
        return {n:hashlib.sha256(z.read(n)).digest() for n in z.namelist()}

def compare(a,b):
    if digest(a)==digest(b):
        return
    if a.suffix.lower()=='.docx':
        old,new=parts(a),parts(b)
        print('Word 变动部件',sorted(n for n in old.keys() | new.keys() if old.get(n)!=new.get(n)))
        print('段落文字差异不核验引注依赖、域或格式，请另查涉及的对象')
    if a.suffix.lower() in ('.docx','.md','.txt','.tex','.py','.bib','.csv','.json'):
        for line in difflib.unified_diff(lines(a),lines(b),n=1,lineterm=''):
            print(line)
    print('文件变动',a.name,digest(a)[:10],digest(b)[:10])

def restore_group(p,names,before,current,reverse):
    folder=directory(reverse)
    original=load(folder/'info.json')['before']
    changed=[]
    save(folder/'restoring.json',dict(source=p.name,targets=names))
    try:
        check(all(original[n]==current[n] for n in names),'预检后文件已变化，请重新核对')
        for n in names:
            install(p/'before'/n,root/n,folder,before[n],current[n])
            changed.append(n)
            save(receipt(folder,n),dict(output=before[n]))
        finish(reverse,{n:before[n] for n in names})
    except (Exception,SystemExit,KeyboardInterrupt) as error:
        remaining={}
        for n in reversed(changed):
            try:
                install(folder/'before'/n,root/n,folder,current[n],before[n])
            except (Exception,SystemExit) as rollback_error:
                remaining[n]=str(rollback_error)
        # An exchange can fail after replacing the file but before changed.append.
        for n in names:
            try:
                if digest(root/n)!=original[n]:
                    remaining.setdefault(n,'当前版本与恢复前不一致，请核对并发保存和反向检查点')
            except OSError as exc:
                remaining.setdefault(n,str(exc))
        report=dict(error=str(error),changed=changed,unresolved=remaining)
        print('恢复失败，已尝试撤回本组变动',report)
        save(folder/'failed.json',report)
        raise

def process(args):
    key=args.key
    p=directory(key)
    meta=load(p/'info.json')
    names=list(dict.fromkeys(relative(v) for v in (args.files or meta['before'])))
    check(all(n in meta['before'] for n in names),'文件不属于这次快照')
    after=load(p/'after.json') if (p/'after.json').is_file() and not (p/'failed.json').exists() else {}
    for n in names:
        source=p/'before'/n
        check(source.resolve()==source and digest(source)==meta['before'][n],'快照校验失败')
    if args.action=='diff':
        if getattr(args,'published',False):
            check(not meta['stage'] and not (p/'failed.json').exists(),'请核对任务类型和恢复状态')
            copies={n:published_copy(p,n) for n in names}
            for n,copy in copies.items():
                print('本次发布的修改',n)
                compare(p/'before'/n,copy)
                print('发布后与当前稿的差异，保留这些变动',n)
                compare(copy,root/n)
            return
        target=root if args.current or not after else p/'after'
        if getattr(args,'working',False):
            target=p/'working'
            for n in names:
                work=target/n
                check(work.is_file() and work.resolve()==work, f'没有可核对的工作副本 {n}')
        for n in names:
            compare(p/'before'/n,target/n)
        return
    stage=args.action=='restore'
    check(stage==meta['stage'],'阶段用 restore，任务用 undo')
    current={n:digest(root/n) for n in names}
    if stage:
        names=[n for n in names if current[n]!=meta['before'][n]]
        for n in names:
            check(tracked_since(p,n,meta['before'][n],current[n]),
                  f'{n} 存在无法归属的修改，停止整份阶段恢复。请按差异局部恢复')
    else:
        check(not (p/'failed.json').exists(),'这次恢复失败，请核对失败记录和反向检查点')
        check(after,'任务未完成，请先比较当前文件')
        names=[n for n in names if after[n]!=meta['before'][n] and current[n]!=meta['before'][n]]
        check(all(current[n]==after[n] for n in names),'存在后续修改，已停止。先用 diff ID --published 核对归属')
        for n in names:
            check(verified_output(p,n,after[n]),f'{n} 结束版本未通过发布校验，禁止整份撤销。先用 diff ID --published 核对归属')
    expected=hashlib.sha256(json.dumps([key,current],sort_keys=True).encode()).hexdigest()[:20]
    print('目标',names,'预检值',expected)
    if not args.apply or not names:
        return
    check(not stage or args.expected==expected,'请按最新预检值恢复阶段')
    reverse=start('撤销恢复 '+key,names,reverse=True)
    print('反向检查点',reverse,flush=True)
    restore_group(p,names,meta['before'],current,reverse)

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
    for op in ['publish-word','publish']:
        command=subs.add_parser(op)
        command.add_argument('key')
        command.add_argument('file')
    for op in ['undo','restore','diff']:
        sub=subs.add_parser(op)
        sub.add_argument('key')
        sub.add_argument('files',nargs='*')
        if op=='diff':
            view=sub.add_mutually_exclusive_group()
            view.add_argument('--current',action='store_true')
            view.add_argument('--working',action='store_true',help='写回前比较初始快照与工作副本')
            view.add_argument('--published',action='store_true',help='局部撤销前分开比较本次发布与后续修改')
        else:
            sub.add_argument('--apply',action='store_true')
            if op=='restore':
                sub.add_argument('--expected')
    a=parser.parse_args()
    if a.action=='list':
        for f in sorted(hist.glob('*/info.json'),reverse=True):
            meta=load(f)
            state='阶段' if meta['stage'] else '完成' if (f.parent/'after.json').exists() else '进行中'
            if (f.parent/'failed.json').exists():
                state='恢复失败待核' if load(f.parent/'failed.json')['unresolved'] else '恢复失败已补偿'
            elif (f.parent/'restoring.json').exists() and state=='进行中':
                state='恢复中断待核'
            print(f.parent.name,state,meta['label'])
    elif a.action in ('begin','stage'):
        print(start(a.label,a.files,a.action=='stage'))
    elif a.action=='finish':
        check(not (directory(a.key)/'restoring.json').exists(),'自动恢复记录不能手动结束，请核对恢复状态')
        finish(a.key)
    elif a.action=='publish-word':
        publish_word(a.key,a.file)
    elif a.action=='publish':
        publish(a.key,a.file)
    else:
        process(a)
