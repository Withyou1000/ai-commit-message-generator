# AI Commit Message Generator

这是一个用来学习 LLM 应用基础的 FastAPI 小项目。

它的功能是：输入一段 `git diff`，调用大模型生成规范的 Conventional Commit message。

这个项目覆盖第一阶段 LLM 应用开发的核心能力：

- 调用 OpenAI Responses API
- 设计 System Prompt
- 处理过长的 `git diff`
- 普通文本输出
- Structured Output，也就是稳定 JSON 输出
- Streaming，也就是打字机式流式输出
- Tool Calling，让模型决定是否调用本地函数
- Retry / Timeout，处理模型调用失败
- Token 用量和成本估算

## 1. 项目启动

进入项目目录：

```powershell
cd C:\Users\22830\Desktop\ai-commit-message-generator
```

创建并激活虚拟环境：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

安装依赖：

```powershell
pip install -r requirements.txt
```

复制环境变量文件：

```powershell
copy .env.example .env
```

打开 `.env`，填写你的 OpenAI API Key：

```text
OPENAI_API_KEY=你的_api_key
OPENAI_BASE_URL=
OPENAI_API_MODE=responses
OPENAI_MODEL=gpt-5.5
OPENAI_INPUT_PRICE_PER_1M=0
OPENAI_OUTPUT_PRICE_PER_1M=0
```

如果你的账号暂时不能使用 `gpt-5.5`，可以把 `OPENAI_MODEL` 改成你账号支持的模型。

如果你使用 GPT 中转站，请看下面的“使用 GPT 中转站”。

启动服务：

```powershell
uvicorn app.main:app --reload
```

启动后打开接口文档：

```text
http://127.0.0.1:8000
```

如果你想看 FastAPI 自动生成的接口文档，打开：

```text
http://127.0.0.1:8000/docs
```

## 2. 如果你使用 uv

如果你已经安装了 `uv`，也可以这样启动：

```powershell
cd C:\Users\22830\Desktop\ai-commit-message-generator
uv venv
uv pip install -r requirements.txt
copy .env.example .env
uv run uvicorn app.main:app --reload
```

## 3. 使用 GPT 中转站

可以使用，但要看中转站兼容哪种接口。

### 12ZX 配置示例

当前项目实测 12ZX 需要使用 OpenAI SDK 的 `chat.completions`，并且 `base_url` 填：

```text
https://ai.12zx.net/v1
```

所以这个项目推荐这样配置 `.env`：

```text
OPENAI_API_KEY=在12ZX官网令牌里复制你的key
OPENAI_BASE_URL=https://ai.12zx.net/v1
OPENAI_API_MODE=chat
OPENAI_MODEL=gpt-5.4
OPENAI_INPUT_PRICE_PER_1M=0
OPENAI_OUTPUT_PRICE_PER_1M=0
```

也可以直接参考项目里的：

```text
.env.12zx.example
```

如果你在 12ZX 控制台里看到别的模型名，比如 Gemini、Claude、DeepSeek 等，`OPENAI_MODEL` 就填它提供的模型 ID。供应商名称 `12ZX` 是平台说明，对这个项目来说不用单独填写。

如果你看到 `Your request was blocked.`，通常是 `OPENAI_BASE_URL` 少了 `/v1`。

如果你不确定当前账号有哪些模型，可以先填好 `.env` 里的 12ZX key，然后运行：

```powershell
python scripts/list_models.py
```

它会尝试从 12ZX 接口列出可用模型。把输出里的某个模型 ID 填到 `OPENAI_MODEL` 即可。

如果返回 `PermissionDeniedError: Your request was blocked.`，通常表示中转站屏蔽了 `/models` 列表接口，不一定代表聊天接口不能用。可以改用最小聊天测试：

```powershell
python scripts/test_chat.py
```

如果它能回复 `OK` 或类似内容，说明当前 `OPENAI_MODEL` 可以调用。

### 情况一：中转站支持 Responses API

如果中转站兼容 OpenAI 的 Responses API，只需要在 `.env` 里配置：

```text
OPENAI_API_KEY=你的中转站_key
OPENAI_BASE_URL=https://你的中转站地址/v1
OPENAI_API_MODE=responses
OPENAI_MODEL=你的模型名
```

注意：`OPENAI_BASE_URL` 通常要填到 `/v1`，不要填到 `/chat/completions`。

例外：如果中转站官方文档明确写的是不带 `/v1`，那就按它的文档来。但 12ZX 在本项目里实测应该使用 `https://ai.12zx.net/v1`。

### 情况二：中转站只支持 Chat Completions

很多 GPT 中转站只兼容 `/v1/chat/completions`。这种情况下改成：

```text
OPENAI_API_KEY=你的中转站_key
OPENAI_BASE_URL=https://你的中转站地址/v1
OPENAI_API_MODE=chat
OPENAI_MODEL=你的模型名
```

`chat` 模式下，项目会自动把这些功能切换到 Chat Completions：

- 普通文本输出
- JSON 输出
- 流式输出
- Tool Calling 示例

不过要注意：不同中转站的兼容程度不一样。有些中转站可能不支持 `response_format` 或 `tools`，这种情况下 `/commit/text` 通常最稳，`/commit/json` 和 `/commit/with-style` 可能需要按中转站文档再调整。

## 4. 接口说明

### 网页界面

浏览器打开：

```text
http://127.0.0.1:8000
```

你可以直接在页面里粘贴 `git diff`，然后点击：

- `生成普通文本`
- `生成 JSON 结果`
- `流式生成`

这样就不需要手写 JSON 请求体。

### GET /health

健康检查接口，用来确认服务是否启动成功。

返回示例：

```json
{
  "status": "ok"
}
```

### POST /commit/text

最基础的模型调用接口。

输入 `git diff`，返回一条普通文本 commit message。

请求示例：

```json
{
  "diff": "diff --git a/app.py b/app.py\n+def login():\n+    return 'ok'",
  "scope_hint": "auth"
}
```

返回示例：

```json
{
  "message": "feat(auth): add login handler",
  "truncated": false
}
```

适合学习：

- 如何发送模型请求
- 如何设计基础 prompt
- 如何拿到普通文本输出

### POST /commit/json

结构化输出接口。

模型会返回稳定 JSON，然后后端用 Pydantic 校验。

返回示例：

```json
{
  "commit": {
    "type": "feat",
    "scope": "auth",
    "summary": "add login handler",
    "body": null,
    "breaking_change": false
  },
  "message": "feat(auth): add login handler",
  "truncated": false,
  "token_usage": {
    "input_tokens": 300,
    "output_tokens": 40,
    "total_tokens": 340
  },
  "estimated_cost": {
    "input_cost_usd": 0,
    "output_cost_usd": 0,
    "total_cost_usd": 0
  }
}
```

适合学习：

- Structured Output
- JSON 校验
- Token 用量统计
- 成本估算
- 模型输出失败后的重试

### POST /commit/stream

流式输出接口。

它会用 Server-Sent Events，也就是 SSE，把模型生成的文本一段一段返回。

适合学习：

- Streaming
- 打字机式输出
- 后端如何边生成边返回

### POST /commit/with-style

Tool Calling 示例接口。

模型可以先决定是否调用本地函数 `get_recent_commit_style()`，获取仓库历史 commit 风格示例，然后再生成最终 commit message。

适合学习：

- Tool Calling 的基本流程
- 模型如何提出函数调用请求
- 后端如何执行真实 Python 函数
- 如何把函数结果交回模型

## 4. 项目架构

整体调用流程：

```text
用户提交 git diff
-> main.py 接收 HTTP 请求
-> diff_utils.py 清洗和截断 diff
-> prompts.py 构造 prompt
-> llm.py 调用 OpenAI
-> schemas.py 校验结构化输出
-> costs.py 估算 token 成本
-> main.py 返回结果
```

文件说明：

```text
app/main.py
```

FastAPI 入口文件，定义所有 HTTP 接口。

```text
app/schemas.py
```

定义请求和响应的数据结构。Structured Output 的 JSON 格式也在这里定义。

```text
app/prompts.py
```

存放 System Prompt 和用户输入模板。

```text
app/diff_utils.py
```

负责清洗和截断 `git diff`，防止输入太长。

```text
app/llm.py
```

项目核心文件，负责：

- 普通文本模型调用
- JSON 结构化模型调用
- 流式模型调用
- Retry / Timeout
- Token usage 读取
- Tool Calling 流程

```text
app/style_tools.py
```

Tool Calling 示例工具。当前用固定 commit 示例，真实项目中可以改成读取 `git log`。

```text
app/config.py
```

读取 `.env` 里的配置，比如 API Key、模型名、超时时间、最大 diff 长度。

```text
app/costs.py
```

根据 token 用量估算调用成本。

## 5. 推荐学习顺序

1. 先看 `app/main.py`，理解接口入口。
2. 再看 `app/schemas.py`，理解请求和响应格式。
3. 再看 `app/prompts.py`，理解如何约束模型。
4. 重点看 `app/llm.py`，理解模型调用、重试、流式输出、结构化输出。
5. 最后看 `app/style_tools.py`，理解 Tool Calling。

更完整的学习资料见：

```text
docs/llm_app_learning_guide.md
```

## 6. 核心认知

LLM 应用不是简单地“问一句，答一句”。

更准确地说，它是一条工程流水线：

```text
输入整理
-> Prompt 构造
-> 模型调用
-> 输出校验
-> 失败重试
-> 成本统计
-> 返回结果
```

这个项目的目的，就是让你用一个小而完整的后端项目，把这条流水线跑通。


