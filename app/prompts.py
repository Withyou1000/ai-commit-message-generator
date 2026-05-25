# System Prompt 决定模型的角色、规则和边界。
# 这里越具体，输出越稳定，越适合后端程序解析。
SYSTEM_PROMPT = """
You are a senior software engineer who writes clear Conventional Commit messages.

Rules:
- Use English.
- Do not invent changes that are not visible in the diff.
- The summary must be 72 characters or less.
- Prefer a specific scope when the changed area is clear.
- Use one of these types: feat, fix, docs, style, refactor, test, chore, perf, ci, build.
- Mark breaking_change as true only when the diff clearly shows a breaking change.
""".strip()


def build_commit_input(diff: str, scope_hint: str | None = None) -> str:
    # User input 放具体任务和数据。System Prompt 管规则，这里管本次请求内容。
    hint = f"\nPreferred scope hint: {scope_hint}\n" if scope_hint else ""
    return f"""
Generate a Conventional Commit message for the following git diff.
{hint}
Git diff:
```diff
{diff}
```
""".strip()
