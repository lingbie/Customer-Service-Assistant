# 电商客服 AI 助手

基于 LLM 大语言模型的智能电商客服系统，集成 RAG 知识库检索增强，支持退换货、物流查询、产品咨询等场景，提供 Web 界面和命令行两种交互方式。

## 功能特性

- **智能对话**：退换货、物流查询、产品咨询、支付问题等核心场景全覆盖
- **RAG 知识库**：基于 LlamaIndex + ChromaDB 向量检索，56 条 FAQ / 14 个分类，支持启动时自动增量同步
- **知识库热更新**：提供 REST API 和前端管理面板，支持 FAQ 增删改查、全量重建索引，无需重启服务
- **意图识别路由**：8 种用户意图自动分类（退换货/物流/商品/支付/投诉/转人工等），转人工等场景直接响应无需 LLM
- **实体提取**：订单号、手机号、快递单号自动识别与槽位填充，手机号自动脱敏
- **双模式交互**：Web 界面（SPA）和命令行终端，共享同一核心引擎
- **流式输出**：Web 端 SSE 实时流式响应，打字效果自然流畅
- **会话持久化**：对话记录保存为本地 JSON，支持历史会话管理与删除
- **安全防护**：XSS 防护、路径穿越防护、IP 限流、输入长度校验
- **淘宝风格 UI**：暖橙色主题，响应式布局，满意度评价弹窗

## 技术栈

| 层面 | 技术 |
|------|------|
| 后端框架 | Python 3.11 + Flask |
| LLM 服务 | 硅基流动（智谱 GLM-5.2），兼容 OpenAI API |
| RAG 检索 | LlamaIndex + ChromaDB + BAAI/bge-m3 Embedding |
| 前端 | 原生 HTML/CSS/JS + marked.js（Markdown 渲染） |
| 部署 | Docker + Docker Compose |
| 测试 | pytest |

## 系统架构

```
用户浏览器 ──HTTP/SSE──→ Flask (web.py) ──→ core.py ──→ OpenAI SDK ──→ 硅基流动 LLM
                               │                  │              ↑
                          storage/sessions/   router.py      rag.py
                                             (意图路由)   (RAG检索)
                                                              ↑
                                                       ChromaDB + FAQ

用户终端 ──stdin──→ cli.py ──→ core.py ──→ 同上
```

## 快速开始

### 1. 克隆并安装依赖

```bash
git clone <your-repo-url>
cd ecommerce-cs-ai
pip install -r requirements.txt
```

### 2. 配置环境变量

在项目根目录创建 `.env` 文件，填入硅基流动 API Key（[注册地址](https://cloud.siliconflow.cn)）：

```env
LLM_API_KEY=sk-your-api-key
EMBEDDING_API_KEY=sk-your-api-key
LLM_BASE_URL=https://api.siliconflow.cn/v1
LLM_MODEL=zai-org/GLM-5.2
```

### 3. 启动服务

**Web 模式（默认）：**

```bash
python main.py
# 或
python main.py --mode web --port 5000
```

浏览器打开 `http://localhost:5000`

**CLI 模式：**

```bash
python main.py --mode cli
```

### 4. Docker 部署（可选）

```bash
docker-compose up -d
```

## 项目结构

```
├── main.py                 # 入口：日志配置 + 参数解析 + 模式分发
├── config.py               # 全局配置（AppConfig dataclass）
├── core.py                 # 核心引擎：LLM 调用、会话管理、实体提取
├── router.py               # 意图识别路由（关键词匹配）
├── rag.py                  # RAG 模块：LlamaIndex + ChromaDB 向量检索
├── web.py                  # Flask API（REST + SSE 流式 + IP 限流）
├── cli.py                  # 命令行交互模式
├── requirements.txt        # Python 依赖
├── Dockerfile              # Docker 构建
├── docker-compose.yml      # Docker 编排
├── knowledge/
│   └── faq.json            # FAQ 知识库（问答对）
├── static/
│   ├── index.html          # 前端页面（淘宝暖橙色 UI）
│   └── app.js              # 前端逻辑（SSE 流式渲染）
└── tests/
    ├── __init__.py         # 测试包初始化
    ├── conftest.py         # pytest fixtures
    ├── test_core.py        # 核心模块测试
    ├── test_router.py      # 意图识别测试
    └── test_rag.py         # RAG 模块测试（含 CRUD、热更新）
```

## 配置说明

主要配置项（`config.py` / `.env`）：

| 配置项 | 默认值 | 环境变量 | 说明 |
|--------|--------|----------|------|
| `api_key` | — | `LLM_API_KEY` | LLM API 密钥（必填） |
| `base_url` | `https://api.siliconflow.cn/v1` | `LLM_BASE_URL` | LLM 服务地址 |
| `model` | `zai-org/GLM-5.2` | `LLM_MODEL` | 模型名称 |
| `embedding_api_key` | — | `EMBEDDING_API_KEY` | Embedding API 密钥（RAG 必填） |
| `embedding_model` | `BAAI/bge-m3` | — | Embedding 模型 |
| `rag_enabled` | `true` | `RAG_ENABLED` | 是否启用 RAG |
| `rag_top_k` | `3` | — | RAG 检索返回条数 |
| `port` | `5000` | — | Web 服务端口 |
| `max_tokens` | `4096` | — | 单次最大生成 token |
| `max_input_length` | `2000` | — | 单条消息最大字符数 |

## 运行测试

```bash
pytest tests/ -v
```

## 知识库管理 API

服务启动后自动检测 `knowledge/faq.json` 变化并增量同步 ChromaDB 索引，同时提供 REST API 进行热更新：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/knowledge` | 查询 FAQ 列表（支持 `?q=` 搜索） |
| GET | `/api/knowledge/categories` | 获取分类列表 |
| GET | `/api/knowledge/stats` | 索引统计信息 |
| POST | `/api/knowledge` | 新增 FAQ |
| PUT | `/api/knowledge/<id>` | 更新 FAQ |
| DELETE | `/api/knowledge/<id>` | 删除 FAQ |
| POST | `/api/knowledge/reload` | 全量重建索引 |

前端内置可视化管理面板，点击顶部「📚 知识库」按钮即可操作。

## License

MIT
