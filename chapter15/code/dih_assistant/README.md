# DIH 助教（DIH Assistant）· 原型

> 第15章「数智人文智能体设计与开发」案例代码。

《数智人文方法与实践》教材答疑智能体。**RAG 检索教材 ＋ SQLite 数据库查询 ＋ 大模型工具调用**，回答学生关于教材的问题，并注明出处小节。目前收录第14章，其他章节放进仓库后重新建库即可。

- 只用 Python 3.9+ 标准库，**不需要 pip 安装任何包**
- 大模型走 OpenAI 兼容接口，默认 DeepSeek；也可换通义千问、Kimi、智谱 GLM、硅基流动等国内服务
- 不配置大模型也能运行（离线检索模式，只返回教材原文片段）

## 三步运行

```bash
# 1. 建库：读取仓库中各章 textbook/ 下的 Word 样章、所有 .md、所有 .csv 数据集，生成 dih.db
python ingest.py ../../..        # 指向 DIH 仓库根目录

# 2. 配置大模型（以 DeepSeek 为例；Windows 用 set 代替 export）
export LLM_API_KEY=sk-你的密钥
export LLM_MODEL=deepseek-chat         # 以 DeepSeek 开放平台“模型与价格”页为准
export TEACHER_TOKEN=自定义教师口令      # 可选，用于查看学生提问统计

# 3. 启动，浏览器打开 http://localhost:8000
python server.py
```

换其他模型只改两行，例如通义千问：`LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1`、`LLM_MODEL=qwen-plus`（模型名以各平台文档为准，需支持 function calling）。

## 它怎么工作

```
学生提问 ──► 大模型（DeepSeek）──► 决定调用哪个工具
                 │   search_textbook  教材知识块 BM25 检索（中文按字二元组，无需分词库）
                 │   list_datasets    列出配套数据表
                 │   query_dataset    只读 SQL 查询（如徐霞客行程中情感为负的地点）
                 ◄── 工具结果
             生成回答：一句话结论＋分点解释＋【14.2.2】出处 ──► 网页展示（可展开原文、点赞/踩）
                                                         └─► 写入 logs 表（匿名），供教师分析难点
```

| 文件 | 作用 |
|---|---|
| `ingest.py` | 建库：Word 按标题切分为知识块（约700字），CSV 导入为 `ds_*` 数据表 |
| `server.py` | 检索、工具调用循环、网页接口 |
| `web/index.html` | 学生端聊天页（答疑模式／引导模式） |
| `dih.db` | 生成的 SQLite 数据库：`chunks` 知识块、`datasets` 数据表目录、`ds_*` 数据、`logs` 提问记录 |

**两种模式**：答疑模式直接解答概念与操作；引导模式用于“思考与练习”和小组项目，只指出相关小节并给启发性提示，不直接给答案。

**教师端**：`http://localhost:8000/api/stats?token=你的口令` 返回最近200条提问、命中小节和评价，可看出哪些小节学生问得最多。

## 部署建议

| 场景 | 做法 | 成本 |
|---|---|---|
| 课堂演示 | 教师笔记本运行，学生连同一 Wi-Fi 访问 `http://教师IP:8000` | 只付大模型调用费 |
| 整学期使用 | 国内云轻量服务器（阿里云、腾讯云等）运行 `python server.py`，可加 Nginx 与 HTTPS | 服务器年费＋调用费 |
| 零代码替代 | 把教材与数据上传到 Dify（可自部署）、扣子 Coze、腾讯元器等平台的知识库 | 平台计费 |

## 注意

- 学生问题会记录在 `dih.db` 的 `logs` 表中（不记录姓名、IP）。页面提醒学生不要输入个人信息；正式使用前请按学校要求告知学生。
- 回答质量取决于教材原文；教材未写到的内容，助教会标注“教材外补充”。
- `query_dataset` 只允许单条 SELECT，数据库以只读方式打开，且禁止读取 `logs` 表。
- 不要把 API 密钥写进代码或提交到公开仓库。
