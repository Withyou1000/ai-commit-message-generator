import json


# 这是给模型看的工具说明。模型不会执行函数，只会返回“我要调用哪个工具和参数”。
COMMIT_STYLE_TOOL = {
    "type": "function",
    "name": "get_recent_commit_style",
    "description": "Return recent commit message examples for the requested repository scope.",
    "parameters": {
        "type": "object",
        "properties": {
            "scope": {
                "type": "string",
                "description": "Likely commit scope, for example auth, api, ui, db, test, or general.",
            }
        },
        "required": ["scope"],
        "additionalProperties": False,
    },
    "strict": True,
}


def get_recent_commit_style(scope: str) -> str:
    # 真实项目里这里可以改成读取 git log、数据库或配置文件。
    # 当前先用固定示例，方便你理解 Tool Calling 的完整流程。
    examples = {
        "auth": [
            "feat(auth): add JWT login flow",
            "fix(auth): reject expired refresh tokens",
        ],
        "api": [
            "feat(api): expose commit generation endpoint",
            "fix(api): validate empty diff payloads",
        ],
        "test": [
            "test(commit): cover diff truncation behavior",
            "test(api): add streaming response smoke test",
        ],
        "general": [
            "feat(commit): generate conventional commit messages",
            "refactor(llm): isolate retry handling",
            "chore(config): document OpenAI model settings",
        ],
    }
    return json.dumps({"scope": scope, "examples": examples.get(scope, examples["general"])})
