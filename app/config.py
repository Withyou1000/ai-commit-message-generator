from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 这些字段会自动从环境变量或 .env 文件读取。
    # 例如 openai_api_key 对应 .env 里的 OPENAI_API_KEY。
    openai_api_key: str
    openai_base_url: str | None = None
    openai_api_mode: Literal["responses", "chat"] = "responses"
    openai_model: str = "gpt-5.4"
    openai_input_price_per_1m: float = 0.0
    openai_output_price_per_1m: float = 0.0
    request_timeout_seconds: float = 30.0
    max_diff_chars: int = 12000

    # 告诉 pydantic-settings 去当前项目目录读取 .env。
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    # 配置通常只需要读取一次，缓存可以避免每个请求都重新解析 .env。
    return Settings()
