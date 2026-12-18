#!/usr/bin/env python3
"""把研读笔记.md 排成选集式书版 PDF：封面、说明、目录、四编、附录进度记录。"""
import re, html, os, sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, PageBreak, KeepTogether, NextPageTemplate)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get('XQ_SRC', os.path.join(ROOT, '研读笔记.md'))
OUT = os.environ.get('XQ_OUT', os.path.join(ROOT, '新青年思想·研读笔记.pdf'))

FD = os.environ.get('XQ_FONT_DIR', os.path.join(ROOT, 'fonts'))
pdfmetrics.registerFont(TTFont('Serif', f'{FD}/NotoSerifSC-400.ttf'))
pdfmetrics.registerFont(TTFont('Serif-Bold', f'{FD}/NotoSerifSC-700.ttf'))
pdfmetrics.registerFont(TTFont('Sans-Bold', f'{FD}/NotoSansSC-700.ttf'))
pdfmetrics.registerFont(TTFont('Sans', f'{FD}/NotoSansSC-400.ttf'))
pdfmetrics.registerFontFamily('Serif', normal='Serif', bold='Serif-Bold', italic='Serif', boldItalic='Serif-Bold')

INK = HexColor('#1a1a1a'); GREY = HexColor('#666666'); RULE = HexColor('#999999')
W, H = A4

def S(name, **kw):
    base = dict(fontName='Serif', fontSize=10.5, leading=17, textColor=INK,
                alignment=TA_JUSTIFY, spaceAfter=6)
    base.update(kw); return ParagraphStyle(name, **base)

stCoverTitle = S('ct', fontName='Serif-Bold', fontSize=34, leading=44, alignment=TA_CENTER)
stCoverSub   = S('cs', fontSize=15, leading=24, alignment=TA_CENTER, textColor=GREY)
stCoverMeta  = S('cm', fontSize=11, leading=20, alignment=TA_CENTER, textColor=GREY)
stPartTitle  = S('pt', fontName='Serif-Bold', fontSize=28, leading=38, alignment=TA_CENTER)
stPartSub    = S('ps', fontSize=12, leading=22, alignment=TA_CENTER, textColor=GREY)
stH1 = S('h1', fontName='Sans-Bold', fontSize=16, leading=24, alignment=TA_LEFT,
         spaceBefore=18, spaceAfter=2, keepWithNext=1)
stSource = S('src', fontSize=9.5, leading=15, textColor=GREY, spaceAfter=8,
             borderPadding=(6,6,6), backColor=HexColor('#f4f1ea'))
stLabel = S('lab', fontName='Sans-Bold', fontSize=11.5, leading=18, spaceBefore=10,
            spaceAfter=4, keepWithNext=1)
stBody = S('body', firstLineIndent=21)
stBullet = S('bul', leftIndent=21, firstLineIndent=0, bulletIndent=7, spaceAfter=4)
stNote = S('note', fontSize=9, leading=14.5, textColor=HexColor('#444444'))
stTocHead = S('toch', fontName='Serif-Bold', fontSize=20, leading=28, alignment=TA_CENTER, spaceAfter=18)

def inline(t):
    t = html.escape(t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'(?<!\*)\*([^*\n]+?)\*(?!\*)', r'<i>\1</i>', t)
    t = t.replace('`', '')
    return t

# ---------- 解析 ----------
text = open(SRC, encoding='utf-8').read()
head, _, rest = text.partition('\n## ')
chunks = re.split(r'\n## ', '\n## ' + rest)
sections = []
for ch in chunks:
    ch = ch.strip()
    if not ch:
        continue
    lines = ch.split('\n')
    title_line = lines[0].strip()
    m = re.match(r'(\d{4}-\d{2}-\d{2}) · (.+?)《(.+?)》(.*)', title_line)
    if m:
        date, author, title, suffix = m.groups()
    else:
        date, author, title, suffix = '', '', title_line, ''
    sections.append(dict(date=date, author=author.strip(), title=title,
                         suffix=suffix.strip(), body='\n'.join(lines[1:]).strip()))
print('sections', len(sections), file=sys.stderr)

PARTS = [
    ('第一编　毛泽东', '《毛泽东选集》一至七卷', lambda a: a == '毛泽东'),
    ('第二编　马克思　恩格斯', '《马克思恩格斯选集》一至四卷',
     lambda a: a in ('马克思', '恩格斯', '马克思恩格斯', '马克思、恩格斯', '马克思和恩格斯')),
    ('第三编　列宁', '《列宁选集》一至四卷', lambda a: a == '列宁'),
    ('第四编　斯大林', '《斯大林选集》一至四卷', lambda a: a == '斯大林'),
]
grouped = []
used = 0
for pname, psub, pred in PARTS:
    items = [s for s in sections if pred(s['author'])]
    used += len(items)
    grouped.append((pname, psub, items))
    print(pname, len(items), file=sys.stderr)
assert used == len(sections), (used, len(sections))

# 进度记录（附录）
prog_lines = []
for line in head.split('\n'):
    line = line.strip()
    if line.startswith('进度：'):
        prog_lines.append(line[3:])
    elif re.match(r'2026-\d{2}-\d{2} ', line):
        prog_lines.append(line)
prog = '\n'.join(prog_lines)

# ---------- 文档 ----------
class Book(BaseDocTemplate):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.part_name = ''
    def afterFlowable(self, fl):
        if isinstance(fl, Paragraph):
            st = fl.style.name
            if st == 'pt':
                self.part_name = fl.getPlainText()
                self.notify('TOCEntry', (0, fl.getPlainText(), self.page))
                self.canv.bookmarkPage(f'part-{self.page}')
                self.canv.addOutlineEntry(fl.getPlainText(), f'part-{self.page}', 0, 0)
            elif st == 'h1':
                txt = fl.getPlainText()
                self.notify('TOCEntry', (1, txt, self.page))
                key = f'sec-{self.page}-{abs(hash(txt)) % 99999}'
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(txt, key, 1, 0)

def deco(canv, doc):
    canv.saveState()
    if doc.page > 1:
        canv.setFont('Sans', 8.5); canv.setFillColor(GREY)
        canv.drawString(2.2*cm, H - 1.55*cm, '新青年思想 · 研读笔记')
        if doc.part_name:
            canv.drawRightString(W - 2.2*cm, H - 1.55*cm, doc.part_name)
        canv.setStrokeColor(RULE); canv.setLineWidth(0.5)
        canv.line(2.2*cm, H - 1.75*cm, W - 2.2*cm, H - 1.75*cm)
        canv.setFont('Serif', 10); canv.setFillColor(INK)
        canv.drawCentredString(W/2, 1.35*cm, f'— {doc.page} —')
    canv.restoreState()

doc = Book(OUT, pagesize=A4, leftMargin=2.2*cm, rightMargin=2.2*cm,
           topMargin=2.3*cm, bottomMargin=2.0*cm,
           title='新青年思想 · 研读笔记', author='Kiki')
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='main')
doc.addPageTemplates([PageTemplate(id='page', frames=[frame], onPage=deco)])

story = []
# 封面
story += [Spacer(1, 5.2*cm),
          Paragraph('新青年思想', stCoverTitle),
          Spacer(1, 0.5*cm),
          Paragraph('研　读　笔　记', S('ct2', fontName='Serif-Bold', fontSize=22, leading=30, alignment=TA_CENTER)),
          Spacer(1, 1.2*cm),
          Paragraph('《毛泽东选集》《马克思恩格斯选集》<br/>《列宁选集》《斯大林选集》', stCoverSub),
          Spacer(1, 2.2*cm),
          Paragraph(f'四套选集正文通读 · 共 {len(sections)} 篇<br/>二〇二六年十二月', stCoverMeta),
          PageBreak()]
# 说明
story += [Paragraph('说　明', stTocHead),
          Paragraph('这个聊天的语库：《毛泽东选集一到七卷》《马克思恩格斯选集》《列宁选集》《斯大林选集》。'
                    '后台默默研读，没有每天定量，能读多少读多少，把思想、语言、方法记下来，融进这个聊天的说话方式里。', stBody),
          Paragraph('研读顺序为循环：毛泽东选集 → 马克思恩格斯选集 → 列宁选集 → 斯大林选集 → 回到毛泽东选集。'
                    '二〇二六年十二月六日至十日，四套选集正文通读完毕，共八百三十六篇。'
                    '列宁选集四卷注释为编辑附属材料，未读。', stBody),
          Paragraph('本书按作者分四编，编内保持研读先后。每篇先列出处提要，次分思想要点、语言风格、方法论三栏，逐条列点。'
                    '研读进度原始记录附于书末。', stBody),
          PageBreak()]
# 目录
toc = TableOfContents()
toc.levelStyles = [
    ParagraphStyle('toc0', fontName='Sans-Bold', fontSize=12.5, leading=22, leftIndent=0, firstLineIndent=0),
    ParagraphStyle('toc1', fontName='Serif', fontSize=10, leading=15.5, leftIndent=14, firstLineIndent=0),
]
toc.dotsMinLevel = 0
story += [Paragraph('目　录', stTocHead), toc, PageBreak()]

for pname, psub, items in grouped:
    story += [Spacer(1, 6*cm), Paragraph(pname, stPartTitle), Spacer(1, 0.6*cm),
              Paragraph(f'{psub}<br/>共 {len(items)} 篇', stPartSub), PageBreak()]
    for s in items:
        head_txt = f"《{s['title']}》{s['suffix']}"
        if s['author'] not in ('毛泽东', '列宁', '斯大林'):
            head_txt = f"{s['author']}　{head_txt}"
        story.append(Paragraph(inline(head_txt), stH1))
        story.append(Paragraph(f"研读日期：{s['date']}", S('d', fontSize=9, leading=13, textColor=GREY, spaceAfter=4)))
        buf = []
        first = True
        def flush():
            global first
            if buf:
                joined = ' '.join(buf)
                if first:
                    story.append(Paragraph('出处提要：' + inline(joined), stSource))
                else:
                    story.append(Paragraph(inline(joined), stBody))
                first = False
                buf.clear()
        for raw in s['body'].split('\n'):
            line = raw.strip()
            if not line or line == '---':
                flush()
            elif re.fullmatch(r'\*\*.+\*\*', line):
                flush()
                label = line.strip('*')
                label = {'语言': '语言风格', '方法': '方法论'}.get(label, label)
                story.append(Paragraph(inline(label), stLabel))
                first = False
            elif line.startswith('- '):
                flush()
                story.append(Paragraph(inline(line[2:]), stBullet, bulletText='•'))
                first = False
            else:
                buf.append(line)
        flush()

# 附录
story += [PageBreak(), Spacer(1, 6*cm), Paragraph('附录　研读进度记录', stPartTitle),
          Spacer(1, 0.6*cm), Paragraph('原始记录照录', stPartSub), PageBreak()]
for line in prog.split('\n'):
    if line.strip():
        story.append(Paragraph(inline(line.strip()), stNote))

doc.multiBuild(story)
print('done', OUT, os.path.getsize(OUT), file=sys.stderr)
