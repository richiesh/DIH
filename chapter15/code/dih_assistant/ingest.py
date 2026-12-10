"""DIH Assistant · 建库脚本
把教材 Word 样章、Markdown（README、提示词卡）切成知识块，把 CSV 数据集导入为数据表，
全部写入一个 SQLite 文件 dih.db。只用 Python 标准库，无需安装任何包。

用法：python ingest.py <DIH 仓库路径> [更多章节文件夹...]
例如（在本文件夹中）：python ingest.py ../../..
"""
import csv, json, re, sqlite3, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
MAX_CHARS = 700  # 每个知识块的大致长度


def docx_blocks(path):
    """按段落读 docx，返回 [(标题层级或0, 文本)]；表格行合并成一段。"""
    root = ET.fromstring(zipfile.ZipFile(path).read('word/document.xml'))
    body = root.find(W + 'body')
    out = []
    for el in body:
        if el.tag == W + 'p':
            st = el.find(f'{W}pPr/{W}pStyle')
            style = st.get(W + 'val') if st is not None else ''
            text = ''.join(t.text or '' for t in el.iter(W + 't')).strip()
            if not text:
                continue
            m = re.match(r'Heading(\d)', style)
            out.append((int(m.group(1)) if m else (1 if style == 'Title' else 0), text))
        elif el.tag == W + 'tbl':
            # 有的标题放在装饰性表格里：先认标题，其余按“行”合并成一段
            for row in el.iter(W + 'tr'):
                cells = []
                for p in row.iter(W + 'p'):
                    st = p.find(f'{W}pPr/{W}pStyle')
                    style = st.get(W + 'val') if st is not None else ''
                    text = ''.join(t.text or '' for t in p.iter(W + 't')).strip()
                    m = re.match(r'Heading(\d)', style)
                    if m and text:
                        out.append((int(m.group(1)), text))
                    elif text:
                        cells.append(text)
                if cells:
                    out.append((0, ' | '.join(cells)))
    return out


def md_blocks(path):
    out = []
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        m = re.match(r'(#{1,3})\s+(.*)', line)
        if m:
            out.append((len(m.group(1)), m.group(2).strip()))
        elif line.strip():
            out.append((0, line.rstrip()))
    return out


def chunk(blocks, source, chapter):
    """按标题分节，节内过长再切分。每块记录“章 > 节 > 小节”路径，便于引用。"""
    chunks, path, buf = [], [], []

    def flush():
        text = '\n'.join(buf).strip()
        buf.clear()
        if len(text) < 20:
            return
        while text:
            part, text = text[:MAX_CHARS], text[MAX_CHARS:]
            if text:  # 尽量在句末或换行处断开
                cut = max(part.rfind('。'), part.rfind('\n'))
                if cut > MAX_CHARS // 2:
                    text = part[cut + 1:] + text
                    part = part[:cut + 1]
            chunks.append(dict(chapter=chapter, source=source,
                               section=' > '.join(path) or (f'第{chapter}章 章首' if chapter else Path(source).stem), text=part.strip()))

    for level, text in blocks:
        if level:
            flush()
            path[:] = path[:level - 1] + [re.sub(r'\s+(必学|重点|难点|拓展)\s*$', r'（\1）', text)]
        else:
            buf.append(text)
    flush()
    return chunks


def sniff_chapter(p):
    m = re.search(r'chapter(\d+)', str(p))
    return int(m.group(1)) if m else 0


def main(roots):
    db = sqlite3.connect('dih.db')
    db.executescript('''
        DROP TABLE IF EXISTS chunks; DROP TABLE IF EXISTS datasets;
        CREATE TABLE chunks(id INTEGER PRIMARY KEY, chapter INT, source TEXT, section TEXT, text TEXT);
        CREATE TABLE datasets(name TEXT PRIMARY KEY, chapter INT, source TEXT, columns TEXT, rows INT, description TEXT);
        CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, ts TEXT DEFAULT CURRENT_TIMESTAMP,
            mode TEXT, question TEXT, answer TEXT, sources TEXT, rating INT);
    ''')
    for t, in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'ds_%'").fetchall():
        db.execute(f'DROP TABLE "{t}"')

    n_chunks = 0
    for root in (Path(r).resolve() for r in roots):
        files = sorted(root.rglob('*'))
        for f in files:
            if any(part.startswith('.') or part == 'dih_assistant' for part in f.relative_to(root).parts) or not f.is_file():
                continue
            ch = sniff_chapter(f.relative_to(root.parent))
            rel = str(f.relative_to(root))
            blocks = None
            if f.suffix == '.docx' and 'textbook' in f.parts:
                blocks = docx_blocks(f)
            elif f.suffix == '.md':
                blocks = md_blocks(f)
            if blocks:
                cs = chunk(blocks, rel, ch)
                db.executemany('INSERT INTO chunks(chapter,source,section,text) VALUES(:chapter,:source,:section,:text)', cs)
                n_chunks += len(cs)
            elif f.suffix == '.csv':
                load_csv(db, f, rel, ch)
    db.commit()
    print(f'知识块 {n_chunks} 个；数据表：')
    for r in db.execute('SELECT name, rows, columns FROM datasets'):
        print(f'  {r[0]}  {r[1]} 行  列：{r[2][:80]}…')


def load_csv(db, f, rel, ch):
    with open(f, encoding='utf-8-sig', newline='') as fh:
        rows = list(csv.reader(fh))
    if len(rows) < 2:
        return
    cols = [re.sub(r'\W', '_', c.strip()) or f'col{i}' for i, c in enumerate(rows[0])]
    name = 'ds_' + re.sub(r'\W', '_', f.stem.lower())
    db.execute(f'CREATE TABLE "{name}" ({", ".join(chr(34)+c+chr(34) for c in cols)})')
    db.executemany(f'INSERT INTO "{name}" VALUES ({",".join("?"*len(cols))})',
                   [r + [''] * (len(cols) - len(r)) for r in rows[1:] if any(r)])
    sample = dict(zip(cols, rows[1]))
    db.execute('INSERT INTO datasets VALUES(?,?,?,?,?,?)',
               (name, ch, rel, ', '.join(cols), len(rows) - 1,
                json.dumps(sample, ensure_ascii=False)[:600]))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
