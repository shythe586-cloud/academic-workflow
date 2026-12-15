"""Offline regression suite. Optional --sandbox NAME creates a fresh directory under cwd."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
from zipfile import ZipFile
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import history
import scope
import stages
import zotero_library as zotero

SANDBOX = None
PLAN = """### 分轮写作进度
接续轮次：2
| 1 | 大纲 | academic-theory | 已完成 | 已同意 |
| 2 | 访谈 | social-research | 进行中 | 接上节 |
| 3 | 讨论 | academic-argument | 待补 | 缺引文 |
| 4 | 附录 | — | 待复核 | 更新了样本 |
"""


class Progress(unittest.TestCase):
    def test_review_status_is_not_evidence(self):
        outline = ('### 项目阶段\n- 拆题：原题两问\n- 取材：精读笔记\n- 论证：比较两个解释\n'
                   '- 提纲：三节安排\n- 正文：论文.docx\n- 自审：')
        for note in ('已完成', '已完成。', '未自审', '尚未核查', '已自审，无问题。',
                     '已复核，未发现问题', '尚未完成自审，准备核对第三节'):
            with self.subTest(note=note):
                self.assertEqual(stages.check_project(outline+note,'delivery')['missing'],['自审'])
        for note in ('第三节与表2核对，未发现问题。', '原文第5页未说明因果，已收窄结论。'):
            self.assertFalse(stages.check_project(outline+note,'delivery')['missing'])

    def test_project_evidence(self):
        text = ('### 项目阶段\n- 拆题：任务书的两问\n- 取材：阅读笔记第2节\n'
                '- 论证：总纲中的反例比较\n- 提纲：已完成\n')
        self.assertEqual(stages.check_project(text, 'draft')['missing'], ['提纲'])
        text = text.replace('已完成', '第三节列有各段证据与字数')
        self.assertEqual(stages.check_project(text, 'draft')['missing'], [])
        self.assertEqual(stages.check_project(text, 'draft', True)['missing'], ['旧稿取舍'])
        text += '- 旧稿取舍：保留论点，换掉无来源案例\n- 正文：正文.md\n'
        self.assertEqual(stages.check_project(text + '- 自审：待补原文\n', 'delivery', True)['missing'], ['自审'])
        self.assertEqual(stages.check_project(text + '- 自审：原文第5页，已收窄结论\n', 'delivery', True)['missing'], [])

    def test_unrelated_records_do_not_pass(self):
        text = '### 项目阶段\n- 拆题：见原题\n## 历史版本\n- 提纲：前一稿的目录\n'
        self.assertIn('提纲', stages.check_project(text, 'draft')['missing'])
        with self.assertRaises(ValueError):
            stages.check_project(text + text, 'draft')

    def test_project_decision(self):
        question = '原选文无法支撑论点，需重新选文'
        text = PLAN.replace('接续轮次：2', f'接续轮次：2\n当前待决：{question}')
        for result in (stages.plan(text), stages.plan(text, [3, 4]), stages.plan(text, status=True)):
            self.assertEqual(result['decision'], question)
            self.assertEqual(result['selected'], [])
            self.assertEqual(result['resume'], 2)
            self.assertEqual(result['completed'], 1)
        resolved = text.replace(question, '无')
        self.assertEqual(stages.plan(resolved)['selected'], [2])
        pending = resolved.replace('已完成 | 已同意', '待确认 | 大纲')
        self.assertEqual(stages.plan(pending, [2])['selected'], [])
        self.assertEqual(stages.plan(PLAN.replace('已同意','大纲待批准'))['waiting'], [1])

    def test_ambiguous_decision(self):
        for value in (' ', '确认研究范围\n当前待决：无'):
            with self.assertRaises(ValueError):
                stages.plan(PLAN + f'当前待决：{value}\n')

    def test_parallel_states(self):
        for state in ['待补','待复核','进行中','已完成']:
            for note in ['审批=待批准；需要补引文','我明确批准前禁止写正文','等我明确同意才写正文','我批准前，不得写正文']:
                text = PLAN.replace('已完成 | 已同意',f'{state} | {note}')
                result = stages.plan(text,[2])
                self.assertEqual(result['selected'],[])
                self.assertEqual(result['issues'][1]['state'],state)
        for note in ['无需确认，直接继续','不需要再次确认','无需 再次 确认','审批=已批准','审批=无需']:
            self.assertEqual(stages.plan(PLAN.replace('已同意',note))['selected'],[2])

    def test_legacy_approval(self):
        a = stages.plan(PLAN.replace('已同意', '等我明确同意才写正文'))
        self.assertEqual(a['selected'], [])
        self.assertEqual(a['waiting'], [1])
        self.assertEqual(stages.plan(PLAN)['selected'], [2])

    def test_explicit_approval(self):
        text = PLAN.replace('已完成 | 已同意', '待确认 | 本人批准后才写')
        for data in [stages.plan(text), stages.plan(text, [2,3]), stages.plan(text, status=True)]:
            self.assertEqual(data['selected'], [])
            self.assertEqual(data['issues'][1]['reason'], '本人批准后才写')
            self.assertEqual(data['resume'], 2)

    def test_status_and_skip(self):
        data = stages.plan(PLAN)
        self.assertEqual(data['issues'][3]['reason'], '缺引文')
        self.assertEqual(data['issues'][4]['reason'], '更新了样本')
        self.assertEqual(stages.plan(PLAN, [4])['pending'], [2,3,4])
        self.assertEqual(stages.plan(PLAN, status=True)['selected'], [])


def word(body='初稿', header='原页眉'):
    stream = BytesIO()
    ns = scope.W[1:-1]
    with ZipFile(stream,'w') as z:
        z.writestr('word/styles.xml', f'<w:styles xmlns:w="{ns}"><w:style w:styleId="S2"><w:name w:val="标题 2"/></w:style></w:styles>')
        z.writestr('word/header1.xml', f'<w:hdr xmlns:w="{ns}"><w:p><w:r><w:t>{header}</w:t></w:r></w:p></w:hdr>')
        heading = '<w:pPr><w:pStyle w:val="S2"/></w:pPr>'
        items = [('3.4 调查',heading),('120 名学生完成问卷',''),(body,''),('讨论',heading)]
        text = ''.join(f'<w:p>{style}<w:r><w:t>{t}</w:t></w:r></w:p>' for t,style in items)
        z.writestr('word/document.xml', f'<w:document xmlns:w="{ns}"><w:body>{text}</w:body></w:document>')
    return stream.getvalue()


class Sections(unittest.TestCase):
    def test_plain_and_mixed(self):
        for prefix in [[],['# 3 调研']]:
            for boundary in ['4 讨论','3.5 讨论','## 3.5 讨论']:
                body=['3.4 方法','120 名学生完成问卷','2.5 小时完成','3.5 小时后复测','仅限本校']
                data=prefix+body+[boundary,'新章节']
                self.assertEqual([data[i] for i in scope.select(data,None,'3.4',1)],body)

    def test_numeric_child(self):
        data=['### 3.4 数据','### 3.4.1 对照','保留','### 3.5 结论']
        self.assertEqual(list(scope.select(data,None,'3.4',1)),[0,1,2])

    def test_markdown(self):
        lines = ['## 3.4 调查','120 名学生完成问卷','2.5 小时','### 3.4.1 结果',
                 '```','## 4 示例','```','分析','## 讨论']
        self.assertEqual(list(scope.select(lines,None,'3.4',1)), list(range(8)))

    def test_word(self):
        with ZipFile(BytesIO(word())) as z:
            data = scope.word_lines(z)
        self.assertEqual(list(scope.select(data,None,'3.4',1)), [0,1,2])

    def test_ambiguous(self):
        with self.assertRaises(ValueError):
            scope.select(['## 3.4 标题','## 3.4 标题'],None,'3.4',1)


class Books(unittest.TestCase):
    def test_wrong_record_never_written(self):
        old = dict(itemType='journalArticle',title='编者按',date='2024',publicationTitle='甲刊',
                   creators=[dict(name='甲')])
        for edits in [dict(publicationTitle='乙刊'),dict(creators=[dict(name='乙')]),
                      dict(itemType='report'),dict(publicationTitle='乙刊',DOI='10.1234/b')]:
            lib=Mock()
            lib.get.return_value=[dict(key='OLD',data=old)]
            with self.assertRaises(ValueError):
                zotero.sync(lib, ['C','R','P'], '测试',dict(data=dict(old,**edits),read=True,note='新结论'),Path.cwd())
            for action in [lib.create,lib.upload,lib.write]:
                action.assert_not_called()
        self.assertTrue(zotero.verify_candidate(old,old))

    def test_chapter_pages(self):
        chapter=dict(self.book,itemType='bookSection',pages='1–10',bookTitle='甲书')
        self.assertTrue(zotero.verify_candidate(chapter,dict(chapter,pages='1-10')))
        with self.assertRaises(ValueError):
            zotero.verify_candidate(chapter,dict(chapter,pages='101-115'))

    def test_full_note_comparison(self):
        marker='AI 精读 · 测试'
        children=[dict(data=dict(itemType='note',tags=[dict(tag=marker)],
                                  note='<h2>'+marker+'</h2><p>不<b>支持</b>该结论</p>'))]
        self.assertTrue(zotero.check_note(children,marker,'<p> 不支持该结论 </p>','KEY'))
        for text in ['支持该结论','<p>不支持</p><p>该结论</p>']:
            with self.assertRaisesRegex(ValueError,'NOTE_CONFLICT'):
                zotero.check_note(children,marker,text,'KEY')

    def setUp(self):
        self.book = dict(itemType='book',title='某书',date='2018',edition='1',publisher='甲社',
                         creators=[dict(creatorType='author',name='甲')], ISBN='978-0-306-40615-7')
        self.lib = SimpleNamespace(get=lambda *a,**kw: [dict(key='A',data=self.book)])

    def test_editions(self):
        other = dict(self.book, ISBN='9780306406164', publisher='乙社', edition='2')
        self.assertIsNone(zotero.match(self.lib,other))
        for key,value in [('edition','3'),('publisher','丙社'),('creators',[dict(name='乙')])]:
            self.assertIsNone(zotero.match(self.lib,dict(self.book,ISBN='',**{key:value})))
        self.assertEqual(zotero.match(self.lib,dict(self.book,ISBN='9780306406157'))['key'],'A')

    def test_uncertain(self):
        for data in [dict(self.book,edition='2'),dict(self.book,ISBN='',creators=[])]:
            with self.assertRaises(ValueError):
                zotero.match(self.lib,data)

    def test_article(self):
        data = dict(itemType='journalArticle',date='2018',title='方法',DOI='doi:10.0000/test')
        lib = SimpleNamespace(get=lambda *a,**kw: [dict(key='X',data=data)])
        self.assertEqual(zotero.match(lib,dict(data,DOI='https://doi.org/10.0000/TEST'))['key'],'X')


class Versions(unittest.TestCase):
    def setUp(self):
        if SANDBOX is None:
            self.skipTest('use --sandbox with a new folder name for integration tests')
        root = SANDBOX/self._testMethodName
        root.mkdir()
        for attr,value in [('root',root),('hist',root/'.history')]:
            change = patch.object(history,attr,value)
            change.start()
            self.addCleanup(change.stop)
        self.doc = root/'稿件.docx'
        self.original = word()
        self.doc.write_bytes(self.original)
        self.buffer = StringIO()
        output = redirect_stdout(self.buffer)
        output.__enter__()
        self.addCleanup(output.__exit__,None,None,None)

    def undo(self,key):
        history.process(SimpleNamespace(key=key,files=[],action='undo',apply=True))

    def prepare(self):
        key = history.start('摘要',[self.doc])
        (history.directory(key)/'working'/self.doc.name).write_bytes(word('改文'))
        return key

    def test_preview_unpublished_work(self):
        key = self.prepare()
        manual = word(header='作者手改')
        self.doc.write_bytes(manual)
        args = SimpleNamespace(key=key, files=[], action='diff', current=False, working=True)
        history.process(args)
        result = self.buffer.getvalue()
        self.assertIn('+改文',result)
        self.assertNotIn('word/header1.xml',result)
        self.assertEqual(self.doc.read_bytes(),manual)
        self.assertFalse((history.directory(key)/'after.json').exists())
        with self.assertRaises(SystemExit):
            history.publish_word(key,self.doc)

    def test_no_working_copy_for_stage(self):
        key=history.start('定稿',[self.doc],stage=True)
        with self.assertRaisesRegex(SystemExit,'工作副本'):
            history.process(SimpleNamespace(key=key, files=[], action='diff', current=False, working=True))

    def test_publish_undo(self):
        key = self.prepare()
        history.publish_word(key,self.doc)
        history.finish(key)
        self.assertIn('改文',scope.lines(self.doc))
        self.undo(key)
        self.assertEqual(self.doc.read_bytes(),self.original)

    def test_concurrent_edit(self):
        key = self.prepare()
        manual = word(header='作者改动')
        self.doc.write_bytes(manual)
        with self.assertRaises(SystemExit):
            history.publish_word(key,self.doc)
        self.assertEqual(self.doc.read_bytes(),manual)

    def test_header_after_publish(self):
        key = self.prepare()
        history.publish_word(key,self.doc)
        manual = word('改文','作者改动')
        self.doc.write_bytes(manual)
        history.finish(key)
        history.compare(history.directory(key)/'before'/self.doc.name,self.doc)
        self.assertIn('word/header1.xml',self.buffer.getvalue())
        with self.assertRaises(SystemExit):
            self.undo(key)
        self.assertEqual(self.doc.read_bytes(),manual)

    def test_published_diff_separates_edits_before_finish(self):
        key = self.prepare()
        history.publish_word(key,self.doc)
        manual = word('用户另改一句','手改页眉')
        self.doc.write_bytes(manual)
        history.finish(key)
        with patch.object(history,'compare',wraps=history.compare) as compare:
            history.process(SimpleNamespace(key=key,files=[],action='diff',published=True))
        first,second = compare.call_args_list
        self.assertEqual(first.args[0].read_bytes(),self.original)
        self.assertIn('改文',scope.lines(first.args[1]))
        self.assertEqual(first.args[1],second.args[0])
        self.assertEqual(second.args[1].read_bytes(),manual)
        self.assertEqual(self.doc.read_bytes(),manual)

    def test_unverified_published_copy_rejected(self):
        key = self.prepare()
        history.publish_word(key,self.doc)
        manual = word('后来保存')
        self.doc.write_bytes(manual)
        history.finish(key)
        (history.directory(key)/'working'/self.doc.name).write_bytes(word('副本另改'))
        with self.assertRaises(SystemExit):
            history.process(SimpleNamespace(key=key,files=[],action='diff',published=True))
        self.assertEqual(self.doc.read_bytes(),manual)

    def test_verified_finish_can_replace_changed_working_copy(self):
        key = self.prepare()
        history.publish_word(key,self.doc)
        history.finish(key)
        folder = history.directory(key)
        (folder/'working'/self.doc.name).write_bytes(word('副本另改'))
        self.assertEqual(history.published_copy(folder,self.doc.name).read_bytes(),self.doc.read_bytes())

    def test_two_saves_during_recovery_require_review(self):
        key = self.prepare()
        history.publish_word(key,self.doc)
        history.finish(key)
        swap = history.exchange
        versions = [word('第一次保存'),word('第二次保存')]
        saves = iter(versions)
        def concurrent(tmp,dest):
            dest.write_bytes(next(saves))
            return swap(tmp,dest)
        with patch.object(history,'exchange',side_effect=concurrent), self.assertRaises(SystemExit):
            self.undo(key)
        report, = history.hist.glob('*/failed.json')
        self.assertIn(self.doc.name, history.load(report)['unresolved'])
        retained = [self.doc.read_bytes()] + [f.read_bytes() for f in report.parent.iterdir() if f.is_file()]
        for version in versions:
            self.assertIn(version,retained)

    def test_legacy(self):
        key = history.start('直接修改',[self.doc])
        self.doc.write_bytes(word('改文','手改'))
        history.finish(key)
        with self.assertRaises(SystemExit):
            self.undo(key)

    def test_last_moment_save(self):
        key=self.prepare()
        swap=history.exchange
        manual=word(header='最后一刻保存')
        def concurrent(tmp,dest):
            if tmp.name.startswith('restore-'):
                dest.write_bytes(manual)
            return swap(tmp,dest)
        with patch.object(history,'exchange',side_effect=concurrent),self.assertRaises(SystemExit):
            history.publish_word(key,self.doc)
        self.assertEqual(self.doc.read_bytes(),manual)

    def test_mixed_undo(self):
        md=history.root/'正文.md'
        md.write_text('old')
        key=history.start('混合修改',[self.doc,md])
        (history.directory(key)/'working'/self.doc.name).write_bytes(word('改文'))
        history.publish_word(key,self.doc)
        md.write_text('user edit')
        history.finish(key)
        with self.assertRaises(SystemExit):
            self.undo(key)
        self.assertEqual(md.read_text(),'user edit')
        self.assertIn('改文',scope.lines(self.doc))

    def test_stage_guard(self):
        stage=history.start('初稿',[self.doc],stage=True)
        args=SimpleNamespace(key=stage,files=[],action='restore',apply=False)
        self.doc.write_bytes(word('手改'))
        with self.assertRaises(SystemExit):
            history.process(args)
        self.doc.write_bytes(self.original)
        key=self.prepare()
        history.publish_word(key,self.doc)
        history.finish(key)
        history.process(args)
        args.expected=self.buffer.getvalue().split()[-1]
        args.apply=True
        history.process(args)
        self.assertEqual(self.doc.read_bytes(),self.original)

    def group(self,conflict):
        a,b = [history.root/n for n in ('原稿.md','副本.md')]
        for f in [a,b]:
            f.write_text('old')
        key = history.start('更新',[a,b])
        for f in [a,b]:
            (history.directory(key)/'working'/f.name).write_text('new')
            history.publish(key,f)
        history.finish(key)
        replace = history.exchange
        def interrupted(src,dest):
            if dest == b:
                if conflict:
                    a.write_text('user edit')
                raise PermissionError('locked')
            return replace(src,dest)
        with patch.object(history,'exchange',side_effect=interrupted),self.assertRaises(PermissionError):
            self.undo(key)
        report, = history.hist.glob('*/failed.json')
        self.assertFalse((report.parent/'after.json').exists())
        self.assertEqual(bool(history.load(report)['unresolved']),conflict)
        self.assertEqual(a.read_text(),'user edit' if conflict else 'new')
        self.assertEqual(b.read_text(),'new')

    def test_compensation(self):
        self.group(False)

    def test_conflict_during_compensation(self):
        self.group(True)


if __name__ == '__main__':
    if '--sandbox' in sys.argv:
        i = sys.argv.index('--sandbox')
        name = sys.argv[i+1]
        if not name or Path(name).name != name or name in ('.','..'):
            raise ValueError('请指定当前目录下未使用的文件夹名')
        SANDBOX = Path.cwd().resolve()/name
        SANDBOX.mkdir()
        sys.argv = sys.argv[:i]+sys.argv[i+2:]
    unittest.main()
