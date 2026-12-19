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
| `deploy/` | 腾讯云一键部署：`setup.sh`、systemd 服务、Nginx 配置、配置文件模板 |
| `dih.db` | 生成的 SQLite 数据库：`chunks` 知识块、`datasets` 数据表目录、`ds_*` 数据、`logs` 提问记录 |

**两种模式**：答疑模式直接解答概念与操作；引导模式用于“思考与练习”和小组项目，只指出相关小节并给启发性提示，不直接给答案。

**教师端**：`http://localhost:8000/api/stats?token=你的口令` 返回最近200条提问、命中小节和评价，可看出哪些小节学生问得最多。

## 部署到腾讯云服务器（推荐）

`deploy/` 里是一键部署脚本：服务器上的 Nginx 在 `dih.dhshubs.com` 首页提供 DIH 助教，同时提供教材网页（如 `/chapter14/web/`）。第14章网页右下角的「💬 DIH 助教」按钮指向 `https://dih.dhshubs.com/`。

1. 腾讯云控制台 → 云服务器／轻量应用服务器 → 防火墙（安全组）放行 **TCP 80 和 443**。
2. 用控制台的「登录」（OrcaTerm）或 SSH 登录服务器，运行：
   ```bash
   curl -fsSL https://raw.githubusercontent.com/richiesh/DIH/main/chapter15/code/dih_assistant/deploy/setup.sh -o setup.sh
   sudo bash setup.sh
   ```
   GitHub 访问慢时，可先把仓库 zip 上传到服务器，解压到 `/opt/dih`，再运行 `sudo bash /opt/dih/chapter15/code/dih_assistant/deploy/setup.sh`。
3. 填写密钥和教师口令（只保存在服务器上，不要发到聊天或提交到仓库）：
   ```bash
   sudo nano /etc/dih-assistant.env
   sudo systemctl restart dih-assistant
   ```
4. 在域名服务商处把 `dih.dhshubs.com` 解析（A 记录）到服务器公网 IP，并按 `deploy/nginx-dih.conf` 开头的说明配置 HTTPS。
5. 打开 `https://dih.dhshubs.com/`（DIH 助教）和 `https://dih.dhshubs.com/chapter14/web/`（第14章网页）。域名生效前可先用 `http://服务器公网IP/` 测试。

| 项目 | 说明 |
|---|---|
| 更新 | 仓库有新内容后再运行一次 `sudo bash setup.sh`：拉取、重建知识库、重启 |
| 日志 | `sudo journalctl -u dih-assistant -f` |
| 防刷 | Nginx 限制每个 IP 每分钟 10 次提问，超出时页面提示稍后再试 |
| 安全 | 数据库在 `/var/lib/dih-assistant/`，配置在 `/etc/dih-assistant.env`，均不在网站目录；`.git`、`.env`、`.db` 文件禁止访问 |
| 域名与 HTTPS | 用域名访问中国内地服务器需先完成 ICP 备案；`nginx-dih.conf` 已写好 `server_name dih.dhshubs.com`，备案和解析完成后申请证书即可 |
| 更换地址 | 改 `chapter14/web/index.html` 末尾的 `DIH_ASSISTANT_URL` |

## 其他部署方式

| 场景 | 做法 | 成本 |
|---|---|---|
| 课堂演示 | 教师笔记本运行，学生连同一 Wi-Fi 访问 `http://教师IP:8000` | 只付大模型调用费 |
| 零代码替代 | 把教材与数据上传到 Dify（可自部署）、扣子 Coze、腾讯元器等平台的知识库 | 平台计费 |

## 注意

- 学生问题会记录在 `dih.db` 的 `logs` 表中（不记录姓名、IP）。页面提醒学生不要输入个人信息；正式使用前请按学校要求告知学生。
- 回答质量取决于教材原文；教材未写到的内容，助教会标注“教材外补充”。
- `query_dataset` 只允许单条 SELECT，数据库以只读方式打开，且禁止读取 `logs` 表。
- 不要把 API 密钥写进代码或提交到公开仓库。
