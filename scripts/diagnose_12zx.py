from pathlib import Path
import sys

from openai import OpenAI
from openai import APIStatusError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings


def test_chat(base_url: str, model: str, api_key: str) -> None:
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=20)
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "只回复 OK"}],
            max_tokens=8,
        )
        content = response.choices[0].message.content
        print(f"OK    base_url={base_url} model={model} response={content!r}")
    except APIStatusError as exc:
        body = exc.response.text[:240].replace("\n", " ")
        print(f"FAIL  base_url={base_url} model={model} status={exc.status_code} body={body}")
    except Exception as exc:
        print(f"FAIL  base_url={base_url} model={model} error={type(exc).__name__}: {exc}")


def main() -> None:
    settings = get_settings()
    base_urls = []
    if settings.openai_base_url:
        base_urls.append(settings.openai_base_url.rstrip("/"))
        base_urls.append(settings.openai_base_url.rstrip("/") + "/v1")

    models = [
        settings.openai_model,
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-3.5-turbo",
        "deepseek-chat",
    ]

    seen = set()
    for base_url in base_urls:
        for model in models:
            key = (base_url, model)
            if key in seen:
                continue
            seen.add(key)
            test_chat(base_url, model, settings.openai_api_key)


if __name__ == "__main__":
    main()

