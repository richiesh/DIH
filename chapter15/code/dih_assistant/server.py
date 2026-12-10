"""DIH Assistant · 《数智人文方法与实践》教材答疑智能体（原型）
RAG（检索教材知识块）＋ 数据库（SQLite 数据表，只读 SQL 查询）＋ 大模型工具调用。
只用 Python 标准库。大模型走 OpenAI 兼容接口，默认 DeepSeek，可换通义千问、Kimi、智谱等。

运行：
  1. python ingest.py ../dih            # 建库，生成 dih.db
  2. 设置环境变量（见 README）后 python server.py
  3. 浏览器打开 http://localhost:8000
未设置 LLM_API_KEY 时进入“离线检索模式”：只返回教材原文片段，不调用大模型。
"""
import json, math, os, re, sqlite3, urllib.request, collections
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

HERE = Path(__file__).parent
DB_PATH = os.environ.get('DIH_DB', str(HERE / 'dih.db'))
BASE_URL = os.environ.get('LLM_BASE_URL', 'https://api.deepseek.com').rstrip('/')
API_KEY = os.environ.get('LLM_API_KEY', '')
MODEL = os.environ.get('LLM_MODEL', 'deepseek-chat')
TEACHER_TOKEN = os.environ.get('TEACHER_TOKEN', '')
PORT = int(os.environ.get('PORT', 8000))
HOST = os.environ.get('HOST', '0.0.0.0')  # 云服务器上配合 Nginx 时设为 127.0.0.1
MAX_TOOL_ROUNDS = 4

# ---------------------------------------------------------------- 检索（RAG）
STOP = set('什么 为什 怎么 如何 哪些 哪里 是什 么是 么叫 一下 请问 可以 我们 这个 那个 的是 是不 不是 有哪 吗？'.split())


def tokens(text):
    """中文按“字二元组”，英文与数字按词。不需要分词库，对教材这种小语料足够。"""
    text = text.lower()
    out = re.findall(r'[a-z0-9][a-z0-9.\-]*', text)
    for run in re.findall(r'[一-鿿]+', text):
        out += [b for b in (run[i:i + 2] for i in range(len(run) - 1)) if b not in STOP] or [run]
    return out


class Index:
    """BM25 检索。知识块在 SQLite 里，启动时读入内存。"""
    def __init__(self, db):
        db.row_factory = sqlite3.Row
        self.docs = [dict(r) for r in db.execute('SELECT id, chapter, source, section, text FROM chunks')]
        # 小节标题词权重×3：问题命中标题时更可能是对应小节
        self.tf = [collections.Counter(tokens(d['section'].split(' > ')[-1]) * 3 + tokens(d['text'])) for d in self.docs]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = collections.Counter(w for t in self.tf for w in t)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - c + .5) / (c + .5)) for w, c in df.items()}

    def search(self, query, k=5, chapter=None):
        q = set(tokens(query))
        scored = []
        for i, tf in enumerate(self.tf):
            if chapter and self.docs[i]['chapter'] != chapter:
                continue
            s = sum(self.idf[w] * tf[w] * 2.2 / (tf[w] + 1.2 * (.25 + .75 * self.len[i] / self.avg))
                    for w in q if w in tf)
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        return [dict(self.docs[i], score=round(s, 2)) for s, i in scored[:k]]


# ---------------------------------------------------------------- 数据库工具
def ro_db():
    return sqlite3.connect(f'file:{DB_PATH}?mode=ro', uri=True)


def query_dataset(sql):
    """只读执行学生/智能体的 SELECT 查询，最多返回 50 行。"""
    if not re.match(r'^\s*(select|with)\b', sql, re.I) or ';' in sql.strip().rstrip(';'):
        return {'error': '只允许单条 SELECT 查询'}
    if re.search(r'\b(logs|sqlite_\w+)\b', sql, re.I):
        return {'error': '该表不对外开放'}
    try:
        con = ro_db()
        cur = con.execute(sql)
        cols = [c[0] for c in cur.description]
        rows = cur.fetchmany(50)
        return {'columns': cols, 'rows': rows, 'note': '最多显示50行'}
    except Exception as e:
        return {'error': str(e)}


def list_datasets():
    con = ro_db()
    return [dict(zip(['table', 'chapter', 'file', 'columns', 'rows', 'sample_row'], r))
            for r in con.execute('SELECT * FROM datasets')]


TOOLS = [
    {'type': 'function', 'function': {
        'name': 'search_textbook',
        'description': '在《数智人文方法与实践》教材正文、提示词卡和章节说明中检索相关段落。回答任何教材问题前先调用。',
        'parameters': {'type': 'object', 'properties': {
            'query': {'type': 'string', 'description': '检索关键词或问题，可中英文'},
            'chapter': {'type': 'integer', 'description': '限定章号，可省略'}},
            'required': ['query']}}},
    {'type': 'function', 'function': {
        'name': 'list_datasets',
        'description': '列出教材配套数据集（SQLite 表名、列名、样例行）。查询数据前先调用。',
        'parameters': {'type': 'object', 'properties': {}}}},
    {'type': 'function', 'function': {
        'name': 'query_dataset',
        'description': '对教材配套数据集执行一条只读 SQLite SELECT 查询，例如统计徐霞客行程中情感为负的地点。列名含中文或保留字时用双引号。',
        'parameters': {'type': 'object', 'properties': {
            'sql': {'type': 'string'}}, 'required': ['sql']}}},
]

SYSTEM = """你是“DIH 助教”，《数智人文方法与实践》（Digital & Intelligent Humanities）数字教材的答疑智能体，服务文科本科生。
工作规则：
1. 先用 search_textbook 检索教材；涉及具体地点、日期、情感编码、统计时，用 list_datasets 和 query_dataset 查数据。
2. 只依据检索到的教材内容和数据作答。教材没有写到的，明确说“教材未涉及”，可以给一般性提示，但要标注“（教材外补充，请自行核实）”。不编造史料、坐标、文献。
3. 每个要点后用【14.2.2】这样的方括号注明出处小节；引用数据时注明表名。
4. 用学生能懂的中文，先给一句话结论，再分点解释，一般不超过300字。学生用英文提问时用英文回答。
5. 坚持教材的人智协同原则：提醒学生核验大模型输出、记录人智协同日志、保护隐私。
{mode_rule}"""

MODE_RULES = {
    'answer': '6. 当前为“答疑模式”：直接、准确地解答概念和操作问题。',
    'tutor': '6. 当前为“引导模式”：学生在做“思考与练习”或小组项目时，不要直接给出完整答案；'
             '先指出教材相关小节，再用1—3个启发性问题或提示引导学生自己完成，必要时给出思路框架。',
}


# ---------------------------------------------------------------- 大模型调用
def llm(messages, tools=None):
    body = {'model': MODEL, 'messages': messages, 'temperature': 0.3}
    if tools:
        body['tools'] = tools
    req = urllib.request.Request(BASE_URL + '/chat/completions', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json',
                                          'Authorization': 'Bearer ' + API_KEY})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)['choices'][0]['message']


def run_tool(name, args, used):
    if name == 'search_textbook':
        hits = INDEX.search(args.get('query', ''), k=5, chapter=args.get('chapter'))
        for h in hits:
            used.setdefault(h['id'], {k: h[k] for k in ('chapter', 'section', 'source', 'text')})
        return [{'section': h['section'], 'source': h['source'], 'text': h['text']} for h in hits]
    if name == 'list_datasets':
        return list_datasets()
    if name == 'query_dataset':
        res = query_dataset(args.get('sql', ''))
        used.setdefault('sql:' + args.get('sql', ''), {'section': '数据查询', 'source': 'SQL', 'text': args.get('sql', '')})
        return res
    return {'error': 'unknown tool'}


def answer(question, history, mode):
    used = {}
    if not API_KEY:  # 离线检索模式
        hits = INDEX.search(question, k=3)
        for h in hits:
            used[h['id']] = h
        text = ('（离线检索模式：未配置大模型，以下是教材中最相关的原文片段）\n\n' +
                '\n\n'.join(f"【{h['section']}】\n{h['text'][:300]}…" for h in hits)) if hits else '教材中没有检索到相关内容。'
        return text, list(used.values())
    messages = [{'role': 'system', 'content': SYSTEM.format(mode_rule=MODE_RULES.get(mode, MODE_RULES['answer']))}]
    messages += [m for m in history[-6:] if m.get('role') in ('user', 'assistant')]
    messages.append({'role': 'user', 'content': question})
    for _ in range(MAX_TOOL_ROUNDS):
        msg = llm(messages, TOOLS)
        calls = msg.get('tool_calls') or []
        if not calls:
            return msg.get('content', ''), list(used.values())
        messages.append({'role': 'assistant', 'content': msg.get('content') or '', 'tool_calls': calls})
        for c in calls:
            try:
                args = json.loads(c['function'].get('arguments') or '{}')
            except json.JSONDecodeError:
                args = {}
            result = run_tool(c['function']['name'], args, used)
            messages.append({'role': 'tool', 'tool_call_id': c['id'],
                             'content': json.dumps(result, ensure_ascii=False)[:6000]})
    messages.append({'role': 'user', 'content': '请根据以上检索结果直接作答。'})
    return llm(messages).get('content', ''), list(used.values())


# ---------------------------------------------------------------- 网页与接口
def log(mode, q, a, sources):
    con = sqlite3.connect(DB_PATH)
    cur = con.execute('INSERT INTO logs(mode, question, answer, sources) VALUES (?,?,?,?)',
                      (mode, q, a, json.dumps([s.get('section') for s in sources], ensure_ascii=False)))
    con.commit()
    return cur.lastrowid


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype='application/json; charset=utf-8'):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path in ('/', '/index.html'):
            return self.send(200, (HERE / 'web' / 'index.html').read_bytes(), 'text/html; charset=utf-8')
        if path == '/api/info':
            return self.send(200, {'model': MODEL if API_KEY else None, 'chunks': len(INDEX.docs)})
        if path == '/api/stats':  # 教师端：最近提问与评价，用于发现学生的难点
            if not TEACHER_TOKEN or f'token={TEACHER_TOKEN}' not in self.path:
                return self.send(403, {'error': '需要 TEACHER_TOKEN'})
            con = sqlite3.connect(DB_PATH)
            rows = con.execute('SELECT ts, mode, question, sources, rating FROM logs ORDER BY id DESC LIMIT 200').fetchall()
            return self.send(200, {'recent': rows})
        self.send(404, {'error': 'not found'})

    def do_POST(self):
        try:
            req = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or '{}')
        except json.JSONDecodeError:
            return self.send(400, {'error': 'bad json'})
        if self.path == '/api/chat':
            q = str(req.get('question', '')).strip()[:1000]
            if not q:
                return self.send(400, {'error': '问题为空'})
            mode = req.get('mode', 'answer')
            try:
                text, sources = answer(q, req.get('history', []), mode)
            except Exception as e:
                return self.send(502, {'error': f'大模型调用失败：{e}'})
            log_id = log(mode, q, text, sources)
            return self.send(200, {'answer': text, 'log_id': log_id, 'sources': [
                {'section': s.get('section'), 'source': s.get('source'), 'text': s.get('text', '')[:400]} for s in sources]})
        if self.path == '/api/rate':
            con = sqlite3.connect(DB_PATH)
            con.execute('UPDATE logs SET rating=? WHERE id=?', (int(req.get('rating', 0)), int(req.get('log_id', 0))))
            con.commit()
            return self.send(200, {'ok': True})
        self.send(404, {'error': 'not found'})

    def log_message(self, *a):
        pass


INDEX = Index(sqlite3.connect(DB_PATH)) if Path(DB_PATH).exists() else None

if __name__ == '__main__':
    if INDEX is None:
        raise SystemExit('找不到 dih.db，请先运行 python ingest.py <DIH仓库路径>')
    print(f'DIH 助教已启动：http://localhost:{PORT}  模型：{MODEL if API_KEY else "离线检索模式"}  知识块：{len(INDEX.docs)}')
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
