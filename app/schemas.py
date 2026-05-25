from typing import Literal
from pydantic import BaseModel, Field


# Conventional Commits 允许的提交类型。Literal 会限制模型 JSON 输出只能使用这些值。
CommitType = Literal["feat", "fix", "docs", "style", "refactor", "test", "chore", "perf", "ci", "build"]


class CommitRequest(BaseModel):
    # 前端或调用方传入的 git diff。后端会先清洗和截断，再交给大模型。
    diff: str = Field(..., min_length=1, description="Raw git diff text.")
    scope_hint: str | None = Field(default=None, description="Optional scope, such as auth, api, ui, db.")


class TokenUsage(BaseModel):
    # OpenAI 返回的 token 用量，用来观察上下文消耗和估算成本。
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class CostEstimate(BaseModel):
    # 价格会变化，所以这里用 .env 里的单价做估算，而不是写死。
    input_cost_usd: float = 0.0
    output_cost_usd: float = 0.0
    total_cost_usd: float = 0.0


class CommitMessage(BaseModel):
    # 这是 Structured Output 的核心结构。模型必须返回符合这个结构的 JSON。
    type: CommitType
    scope: str | None = None
    summary: str = Field(..., max_length=72)
    body: str | None = None
    breaking_change: bool = False


class CommitJsonResponse(BaseModel):
    # /commit/json 的完整响应：既有结构化字段，也有拼好的最终 commit message。
    commit: CommitMessage
    message: str
    truncated: bool
    token_usage: TokenUsage
    estimated_cost: CostEstimate


class ToolCommitResponse(BaseModel):
    # /commit/with-style 用来演示 Tool Calling：记录模型实际调用过哪些工具。
    message: str
    tool_calls: list[str]
    truncated: bool
