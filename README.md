# 电商客服 AI 助手

基于 LLM 大语言模型的智能电商客服系统，支持退换货咨询、物流查询、产品咨询等场景，提供 Web 界面和命令行两种交互方式，并自动从用户消息中提取订单号、手机号等关键信息。

## 功能特性

- 智能客服对话：退换货咨询、物流查询、产品咨询三大核心场景
- 实体自动提取：订单号、手机号、快递单号自动识别与槽位填充
- 双模式交互：Web 界面（SPA）和命令行终端，共享同一核心引擎
- 流式输出：Web 端 SSE 实时流式响应，打字效果自然流畅
- 会话持久化：对话记录和槽位状态保存为本地 JSON，支持历史会话回溯
- 输入安全：手机号自动脱敏、XSS 防护、路径穿越防护、输入长度校验

## 技术栈

Python 3.11 + Flask + Ollama（qwen2:7b）+ OpenAI SDK + 原生 HTML/CSS/JS

## 系统架构

```
用户浏览器 ──HTTP/SSE──→ Flask (web.py) ──→ core.py ──→ OpenAI SDK ──→ Ollama LLM
                               │                  │
                          sessions/*.json    config.py

用户终端 ──stdin──→ cli.py ──→ core.py ──→ 同上
```

核心模块 `core.py` 被 web 和 cli 共用，统一处理 LLM 调用、实体提取、会话管理等全部业务逻辑。

## 环境要求

- Python 3.10+
- Ollama 已安装并运行（或其他 OpenAI 兼容 API 服务）
- 已拉取模型 `qwen2:7b`（或配置 `.env` 使用其他模型）

## 快速开始

### 1. 安装 Ollama 并拉取模型

```bash
# 安装 Ollama（如已安装可跳过）
# macOS/Linux: curl -fsSL https://ollama.com/install.sh | sh
# Windows: 从 https://ollama.com 下载安装包

ollama pull qwen2:7b
ollama serve
```

### 2. 安装 Python 依赖

```bash
pip install flask flask-cors openai httpx python-dotenv tiktoken
```

### 3. 配置环境变量

```bash
cp .env.example .env
```

`.env` 文件内容：

```env
LLM_API_KEY=ollama
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=qwen2:7b

# 可选配置
# ECOMMERCE_DEBUG=true
# PORT=5000
```

如需对接其他 OpenAI 兼容 API（如 DashScope、DeepSeek 等），修改 `LLM_BASE_URL`、`LLM_API_KEY` 和 `LLM_MODEL` 即可。

### 4. 启动 Web 模式

```bash
python main.py --mode web --port 5000
```

浏览器打开 `http://localhost:5000` 即可使用。

### 5. 启动 CLI 模式

```bash
python main.py --mode cli
```

支持历史会话选择、命令输入，输入 `save` 手动保存，`exit`/`quit` 退出。

## 项目结构

```
├── main.py              # 主入口：参数解析 + 模式分发（web / cli）
├── config.py            # 全局配置（AppConfig dataclass）+ 校验
├── core.py              # 核心引擎：LLM 调用、实体提取、会话管理
├── web.py               # Flask Web 服务（REST + SSE 流式）
├── cli.py               # 命令行交互终端
├── test_api.py          # API 连通性测试
├── test_llm.py          # LLM 直连测试
├── static/
│   ├── index.html       # 前端页面（含嵌入 CSS）
│   └── app.js           # 前端交互逻辑（SPA + SSE 流式渲染）
├── sessions/            # 会话持久化目录（JSON 文件）
└── .env.example         # 环境变量模板
```

## 配置说明

所有配置项集中定义在 `config.py` 的 `AppConfig` 中：

| 配置项 | 默认值 | 环境变量 | 说明 |
|---|---|---|---|
| `api_key` | `ollama` | `LLM_API_KEY` | LLM API 密钥 |
| `base_url` | `http://localhost:11434/v1` | `LLM_BASE_URL` | LLM 服务地址 |
| `model` | `qwen2:7b` | `LLM_MODEL` | 使用的模型名称 |
| `max_tokens` | 4096 | — | 单次生成最大 token 数 |
| `context_length` | 32768 | — | 上下文窗口大小 |
| `port` | 5000 | `PORT` | Web 服务端口 |
| `debug` | false | `ECOMMERCE_DEBUG` | 调试模式 |
| `max_input_length` | 2000 | — | 单条消息最大字符数 |
| `save_dir` | sessions | — | 会话文件存储目录 |

实体提取规则（正则）：
- 订单号：`\b\d{14,20}\b`
- 手机号：`\b1[3-9]\d{9}\b`
- 快递单号：`\b[A-Z]{2}\d{9,13}\b` 或 `\b\d{12,18}\b`

## 注意事项

- 默认依赖本地 Ollama 服务，请确保 `ollama serve` 已在运行
- 输入长度默认限制 2000 字符，超出将被截断或拒绝
- 手机号在槽位存储和日志中会自动脱敏（如 `138****1234`）
- `session_id` 仅允许字母、数字、下划线、连字符和点号，长度不超过 64 字符，防止路径穿越
- `save_dir` 必须为相对路径（相对于项目根目录），不可指定绝对路径
- 消息超上下文窗口时会按轮次裁剪，保证 user-assistant 消息成对

## License

MIT
