def normalize_diff(diff: str) -> str:
    # 统一换行符，避免 Windows/Linux 换行差异影响 prompt。
    return diff.replace("\r\n", "\n").strip()


def truncate_diff(diff: str, max_chars: int) -> tuple[str, bool]:
    # git diff 可能非常长，超过模型上下文或导致成本过高，所以需要截断。
    cleaned = normalize_diff(diff)
    if len(cleaned) <= max_chars:
        return cleaned, False

    # 保留开头和结尾：开头通常有文件名和主要变更，结尾可能有测试或配置变化。
    head_size = int(max_chars * 0.75)
    tail_size = max_chars - head_size

    truncated = (
        cleaned[:head_size]
        + "\n\n[... middle of diff omitted because it was too long ...]\n\n"
        + cleaned[-tail_size:]
    )
    return truncated, True
