import json
import time
from collections.abc import Iterator
from typing import Any

from openai import APIError, APITimeoutError, OpenAI, RateLimitError
from pydantic import ValidationError

from app.config import Settings
from app.costs import estimate_cost
from app.prompts import SYSTEM_PROMPT, build_commit_input
from app.schemas import CommitJsonResponse, CommitMessage, CostEstimate, TokenUsage, ToolCommitResponse
from app.style_tools import COMMIT_STYLE_TOOL, get_recent_commit_style


RETRYABLE_ERRORS = (APITimeoutError, RateLimitError, APIError)
OUTPUT_ERRORS = (ValueError, ValidationError)


def make_client(settings: Settings) -> OpenAI:
    # timeout 可以避免请求卡死；真实后端一定要设置。
    kwargs: dict[str, Any] = {
        "api_key": settings.openai_api_key,
        "timeout": settings.request_timeout_seconds,
    }
    if settings.openai_base_url:
        # 使用 GPT 中转站或 OpenAI-compatible 服务时，在 .env 里配置 OPENAI_BASE_URL。
        kwargs["base_url"] = settings.openai_base_url
    return OpenAI(**kwargs)


def format_commit_message(commit: CommitMessage) -> str:
    # 把结构化 JSON 再组装成标准 commit message 文本。
    scope = f"({commit.scope})" if commit.scope else ""
    header = f"{commit.type}{scope}: {commit.summary}"

    if not commit.body and not commit.breaking_change:
        return header

    parts = [header]
    if commit.body:
        parts.append(commit.body)
    if commit.breaking_change:
        parts.append("BREAKING CHANGE: Review the diff for migration details.")
    return "\n\n".join(parts)


def usage_from_response(response) -> TokenUsage:
    # 不同调用方式下 usage 可能不存在，所以这里做一层安全兜底。
    usage = getattr(response, "usage", None)
    if usage is None:
        return TokenUsage()

    input_tokens = getattr(usage, "input_tokens", 0) or 0
    output_tokens = getattr(usage, "output_tokens", 0) or 0
    total_tokens = getattr(usage, "total_tokens", input_tokens + output_tokens) or 0
    return TokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )


def call_json_with_retry(
    *,
    diff: str,
    scope_hint: str | None,
    truncated: bool,
    settings: Settings,
    max_retries: int = 3,
) -> CommitJsonResponse:
    client = make_client(settings)
    last_error: Exception | None = None

    for attempt in range(max_retries):
        try:
            if settings.openai_api_mode == "chat":
                return call_json_with_chat(
                    client=client,
                    diff=diff,
                    scope_hint=scope_hint,
                    truncated=truncated,
                    settings=settings,
                )

            # responses.parse 会让 SDK 帮我们把模型输出解析成 Pydantic 对象。
            response = client.responses.parse(
                model=settings.openai_model,
                instructions=SYSTEM_PROMPT,
                input=build_commit_input(diff, scope_hint),
                text_format=CommitMessage,
            )
            commit = response.output_parsed
            if commit is None:
                raise ValueError("The model did not return a valid structured commit message.")

            # 模型返回结构化结果后，再补充 token 用量和成本估算。
            usage = usage_from_response(response)
            cost = estimate_cost(
                usage,
                settings.openai_input_price_per_1m,
                settings.openai_output_price_per_1m,
            )
            return CommitJsonResponse(
                commit=commit,
                message=format_commit_message(commit),
                truncated=truncated,
                token_usage=usage,
                estimated_cost=cost,
            )
        except RETRYABLE_ERRORS + OUTPUT_ERRORS as exc:
            # API 抖动、限流、超时、JSON 校验失败都可以重试。
            # 指数退避：第 1 次等 1 秒，第 2 次等 2 秒，第 3 次等 4 秒。
            last_error = exc
            time.sleep(2**attempt)

    raise RuntimeError(f"OpenAI request failed after {max_retries} attempts: {last_error}")


def call_text_with_retry(
    *,
    diff: str,
    scope_hint: str | None,
    settings: Settings,
    max_retries: int = 3,
) -> str:
    client = make_client(settings)
    last_error: Exception | None = None

    for attempt in range(max_retries):
        try:
            if settings.openai_api_mode == "chat":
                response = client.chat.completions.create(
                    model=settings.openai_model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT + "\nReturn only the final commit message text."},
                        {"role": "user", "content": build_commit_input(diff, scope_hint)},
                    ],
                )
                return response.choices[0].message.content.strip()

            # 普通文本输出适合 CLI 或简单接口，但稳定性不如 Structured Output。
            response = client.responses.create(
                model=settings.openai_model,
                instructions=SYSTEM_PROMPT + "\nReturn only the final commit message text.",
                input=build_commit_input(diff, scope_hint),
            )
            return response.output_text.strip()
        except RETRYABLE_ERRORS as exc:
            # 文本接口这里只处理 API 层面的失败。
            last_error = exc
            time.sleep(2**attempt)

    raise RuntimeError(f"OpenAI request failed after {max_retries} attempts: {last_error}")


def stream_commit_message(
    *,
    diff: str,
    scope_hint: str | None,
    settings: Settings,
) -> Iterator[str]:
    client = make_client(settings)
    if settings.openai_api_mode == "chat":
        stream = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT + "\nReturn only the final commit message text."},
                {"role": "user", "content": build_commit_input(diff, scope_hint)},
            ],
            stream=True,
        )

        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
        return

    # stream=True 会让模型边生成边返回 token，适合做打字机效果。
    stream = client.responses.create(
        model=settings.openai_model,
        instructions=SYSTEM_PROMPT + "\nReturn only the final commit message text.",
        input=build_commit_input(diff, scope_hint),
        stream=True,
    )

    for event in stream:
        # Responses API 的流式结果是事件流，我们只关心文本增量事件。
        if event.type == "response.output_text.delta":
            yield event.delta


def call_with_style_tool(
    *,
    diff: str,
    scope_hint: str | None,
    truncated: bool,
    settings: Settings,
) -> ToolCommitResponse:
    client = make_client(settings)
    if settings.openai_api_mode == "chat":
        return call_with_style_tool_chat(
            client=client,
            diff=diff,
            scope_hint=scope_hint,
            truncated=truncated,
            settings=settings,
        )

    # Tool Calling 第一步：把用户请求和可用工具一起交给模型。
    input_list = [
        {
            "role": "user",
            "content": build_commit_input(diff, scope_hint)
            + "\n\nIf repository style examples would help, call get_recent_commit_style first.",
        }
    ]

    first_response = client.responses.create(
        model=settings.openai_model,
        instructions=SYSTEM_PROMPT,
        tools=[COMMIT_STYLE_TOOL],
        tool_choice="auto",
        parallel_tool_calls=False,
        input=input_list,
    )

    # 模型可能直接回答，也可能返回 function_call。这里把模型第一轮输出放回上下文。
    input_list += first_response.output
    tool_calls: list[str] = []

    for item in first_response.output:
        if item.type != "function_call":
            continue
        if item.name != "get_recent_commit_style":
            continue

        args = json.loads(item.arguments)
        scope = args.get("scope", "general")
        tool_calls.append(f"get_recent_commit_style(scope={scope})")
        # Tool Calling 第二步：后端真正执行本地函数，并把结果作为 function_call_output 交回模型。
        input_list.append(
            {
                "type": "function_call_output",
                "call_id": item.call_id,
                "output": get_recent_commit_style(scope),
            }
        )

    if not tool_calls:
        # 如果模型认为不需要工具，就直接使用第一轮回答。
        return ToolCommitResponse(
            message=first_response.output_text.strip(),
            tool_calls=[],
            truncated=truncated,
        )

    # Tool Calling 第三步：模型拿到工具结果后，再生成最终 commit message。
    final_response = client.responses.create(
        model=settings.openai_model,
        instructions=SYSTEM_PROMPT + "\nReturn only the final commit message text.",
        tools=[COMMIT_STYLE_TOOL],
        input=input_list,
    )
    return ToolCommitResponse(
        message=final_response.output_text.strip(),
        tool_calls=tool_calls,
        truncated=truncated,
    )


def call_json_with_chat(
    *,
    client: OpenAI,
    diff: str,
    scope_hint: str | None,
    truncated: bool,
    settings: Settings,
) -> CommitJsonResponse:
    # Chat Completions 兼容模式：适合只支持 /v1/chat/completions 的 GPT 中转站。
    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
                + "\nReturn only JSON that matches this shape: "
                + '{"type":"feat","scope":"auth","summary":"add login handler","body":null,"breaking_change":false}',
            },
            {"role": "user", "content": build_commit_input(diff, scope_hint)},
        ],
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content or "{}"
    commit = CommitMessage.model_validate_json(content)
    usage = TokenUsage(
        input_tokens=getattr(response.usage, "prompt_tokens", 0) or 0,
        output_tokens=getattr(response.usage, "completion_tokens", 0) or 0,
        total_tokens=getattr(response.usage, "total_tokens", 0) or 0,
    )
    cost = estimate_cost(
        usage,
        settings.openai_input_price_per_1m,
        settings.openai_output_price_per_1m,
    )
    return CommitJsonResponse(
        commit=commit,
        message=format_commit_message(commit),
        truncated=truncated,
        token_usage=usage,
        estimated_cost=cost,
    )


def call_with_style_tool_chat(
    *,
    client: OpenAI,
    diff: str,
    scope_hint: str | None,
    truncated: bool,
    settings: Settings,
) -> ToolCommitResponse:
    # Chat Completions 的工具格式和 Responses API 不一样，所以单独实现一份兼容流程。
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_recent_commit_style",
                "description": COMMIT_STYLE_TOOL["description"],
                "parameters": COMMIT_STYLE_TOOL["parameters"],
            },
        }
    ]
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": build_commit_input(diff, scope_hint)
            + "\n\nIf repository style examples would help, call get_recent_commit_style first.",
        },
    ]

    first_response = client.chat.completions.create(
        model=settings.openai_model,
        messages=messages,
        tools=tools,
        tool_choice="auto",
    )
    first_message = first_response.choices[0].message
    tool_calls = first_message.tool_calls or []

    if not tool_calls:
        return ToolCommitResponse(
            message=(first_message.content or "").strip(),
            tool_calls=[],
            truncated=truncated,
        )

    messages.append(first_message.model_dump(exclude_none=True))
    called_tools: list[str] = []

    for tool_call in tool_calls:
        if tool_call.function.name != "get_recent_commit_style":
            continue

        args = json.loads(tool_call.function.arguments)
        scope = args.get("scope", "general")
        called_tools.append(f"get_recent_commit_style(scope={scope})")
        messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": get_recent_commit_style(scope),
            }
        )

    final_response = client.chat.completions.create(
        model=settings.openai_model,
        messages=messages + [{"role": "user", "content": "Now return only the final commit message text."}],
    )
    return ToolCommitResponse(
        message=(final_response.choices[0].message.content or "").strip(),
        tool_calls=called_tools,
        truncated=truncated,
    )
