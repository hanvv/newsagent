# 📰 NewsAgent — 新闻热点写作 Agent

自动抓取多平台新闻热点，AI 生成文章，一键发布到微信公众号。

## 工作流程

```
抓取热点 → 用户筛选主题 → AI 生成文章 → 用户审核编辑 → 发布到公众号
```

## 快速开始

### 1. 安装依赖

```bash
cd D:\Desktop\newsagent
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，至少配置一个 LLM 的 API Key：

```env
# LLM API Keys（三选一即可）
ANTHROPIC_API_KEY=sk-ant-your-key-here
# OPENAI_API_KEY=sk-your-key-here
# DEEPSEEK_API_KEY=sk-your-key-here

# 默认 LLM 提供方：claude | openai | deepseek
LLM_PROVIDER=claude
```

### 3. 跑测试验证

```bash
pytest -v
```

全部通过即可开始使用。

## CLI 使用

### 查看热点

```bash
python -m newsagent.main hot
```

自动抓取所有启用的新闻源 → 展示热点列表 → 选择编号写文章。

### 其他命令

| 命令 | 功能 |
|------|------|
| `python -m newsagent.main hot` | 查看热点，选择主题写文章 |
| `python -m newsagent.main write <topic_id>` | 为指定热点生成文章 |
| `python -m newsagent.main list` | 查看文章列表 |
| `python -m newsagent.main list --status draft` | 查看草稿 |
| `python -m newsagent.main preview <article_id>` | 预览文章 |
| `python -m newsagent.main edit <article_id>` | 编辑文章（打开文本编辑器） |
| `python -m newsagent.main publish <article_id>` | 发布到公众号 |
| `python -m newsagent.main config` | 查看当前配置 |
| `python -m newsagent.main config --provider claude` | 切换 LLM 模型 |
| `python -m newsagent.main add-rss --name "虎嗅" --url "https://..."` | 添加 RSS 源 |
| `python -m newsagent.main toggle <source_id> 0` | 禁用新闻源 |

## Web 界面

```bash
python -m newsagent.web.app
```

浏览器打开 http://127.0.0.1:8000

### 功能页面

| 路由 | 说明 |
|------|------|
| `/hot` | 🔥 热点列表 — 刷新、筛选、为热点写文章 |
| `/articles` | 📄 文章管理 — 按状态筛选、编辑、发布 |
| `/articles/{id}` | ✏️ 文章编辑器 — Markdown 编辑 + 实时预览 |
| `/settings` | ⚙️ 系统设置 — 切换 LLM、管理新闻源、添加 RSS |

## 配置 LLM

支持三种 LLM 提供方，可在 CLI 或 Web 设置页面随时切换：

```bash
python -m newsagent.main config --provider claude     # Claude
python -m newsagent.main config --provider openai     # OpenAI
python -m newsagent.main config --provider deepseek   # DeepSeek
```

### 自定义 Base URL（API 网关 / 代理）

在 `.env` 中配置自定义 API 地址：

```env
# 使用 API 代理或兼容接口
ANTHROPIC_BASE_URL=https://your-gateway.com/anthropic
OPENAI_BASE_URL=https://your-gateway.com/v1
```

### 自定义模型

在 `.env` 中指定每个 provider 使用的模型名称：

```env
ANTHROPIC_MODEL=claude-sonnet-4-6
OPENAI_MODEL=gpt-4o-mini
DEEPSEEK_MODEL=deepseek-chat
```

也可以 CLI 切换时指定模型：

```bash
python -m newsagent.main config --provider openai --model gpt-4o-mini
```

或者在 Web 设置页面的 LLM 配置区直接填写模型名称。
```

也可以在 Web 设置页面的「LLM 模型配置」中输入 Base URL 并保存。留空则使用官方默认地址。

默认模型：
- Claude → `claude-sonnet-4-6`
- OpenAI → `gpt-4o`
- DeepSeek → `deepseek-chat`

## 新闻源

### 内置源（默认启用）

| 源 | 类型 | 说明 |
|----|------|------|
| 知乎热榜 | API | 知乎首页热榜前 50 |
| 36氪快讯 | API | 36氪实时快讯 |
| 掘金热门 | API | 掘金推荐流 |

### 自定义 RSS 源

在设置页面或通过 CLI 添加：

```bash
python -m newsagent.main add-rss --name "虎嗅" --url "https://www.huxiu.com/rss/0.xml"
```

## 微信公众号发布

### 前置条件

1. 拥有一个微信**服务号**或**已认证的订阅号**
2. 在公众号后台 → 开发 → 基本配置中获取 **AppID** 和 **AppSecret**
3. 在公众号后台 → 设置 → 安全中心 → IP 白名单中添加运行服务器的 IP

### 配置

编辑 `.env`：

```env
WECHAT_APPID=wx1234567890abcdef
WECHAT_APPSECRET=your-app-secret
```

发布流程：文章保存后 → 编辑审核 → 执行 `publish` 命令 → 自动创建微信草稿并提交发布。

## 写作风格

| 风格 | 字数 | 适用场景 |
|------|------|----------|
| 深度分析 | ~3000 字 | 数据驱动，专业深度阅读 |
| 轻松解读 | ~1500 字 | 通俗易懂，适合公众号 |
| 快讯短评 | ~500 字 | 快速点评，直击重点 |
| 自定义 | 用户指定 | 自由发挥 |

## 项目结构

```
newsagent/
├── newsagent/
│   ├── main.py              # CLI 入口（Click 命令定义）
│   ├── config.py             # 配置管理（环境变量）
│   ├── database.py           # SQLite 数据库 CRUD
│   ├── sources/              # 新闻源抓取
│   │   ├── base.py           # 抽象基类
│   │   ├── zhihu.py          # 知乎热榜
│   │   ├── kr36.py           # 36氪快讯
│   │   ├── juejin.py         # 掘金热门
│   │   ├── rss.py            # RSS 订阅
│   │   └── manager.py        # 源调度 + 去重
│   ├── writer/               # LLM 文章生成
│   │   ├── base.py           # 抽象基类
│   │   ├── claude.py         # Claude API
│   │   ├── openai.py         # OpenAI API
│   │   ├── deepseek.py       # DeepSeek API
│   │   ├── styles.py         # 写作风格预设
│   │   └── prompts.py        # Prompt 模板
│   ├── publisher/            # 公众号发布
│   │   ├── wechat.py         # 微信 API 封装
│   │   └── templates.py      # Markdown → 微信 HTML
│   ├── models/
│   │   └── schema.py         # Pydantic 数据模型
│   ├── cli/                  # CLI 命令实现
│   │   ├── hot.py            # hot 命令
│   │   ├── write.py          # write 命令
│   │   ├── articles.py       # list/edit/preview/publish
│   │   └── config.py         # config 命令
│   └── web/                  # Web 界面
│       ├── app.py            # FastAPI 应用
│       ├── routes/           # API 路由
│       ├── templates/        # Jinja2 模板（Alpine.js）
│       └── static/           # CSS 样式
├── tests/                    # 测试（42 个，100% 通过）
├── docs/plans/               # 设计文档
├── .env.example              # 环境变量模板
└── requirements.txt          # Python 依赖
```

## 技术栈

| 层 | 技术 |
|----|------|
| 核心语言 | Python 3.10+ |
| CLI 框架 | Click + Rich |
| Web 框架 | FastAPI + Jinja2 |
| 前端交互 | Alpine.js |
| 数据库 | SQLite（WAL 模式） |
| LLM 调用 | Anthropic SDK + OpenAI SDK |
| 新闻抓取 | httpx + feedparser |
| 测试 | pytest + pytest-asyncio |

## License

MIT
