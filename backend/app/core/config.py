"""集中配置：全部来自环境变量，启动时集中校验、快速失败。"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _resolve_env_file() -> Path:
    """默认读 backend/.env；设置 WORKBENCH_ENV_FILE 可切换到测试配置。"""
    override = os.getenv("WORKBENCH_ENV_FILE", "").strip()
    if not override:
        return BACKEND_DIR / ".env"
    path = Path(override).expanduser()
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return path


ENV_FILE = _resolve_env_file()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # 应用
    app_name: str = "个人日常工作台"
    debug: bool = False
    log_level: str = "INFO"

    # 数据库
    database_url: str = (
        "postgresql+psycopg://workbench:workbench@localhost:5432/workbench"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # 数据保留
    retention_days: int = 15
    cleanup_interval_hours: int = 6

    # 可选鉴权（留空不启用）
    api_key: str = ""

    # 危险操作开关：/api/reset 清空全部数据，默认禁用，仅测试环境显式开启
    allow_reset: bool = False

    # CORS
    cors_origins: str = (
        "http://localhost:8000,http://127.0.0.1:8000,http://localhost:8080"
    )

    @field_validator("retention_days", "cleanup_interval_hours", "db_pool_size")
    @classmethod
    def _must_be_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("配置项必须为正整数")
        return value

    @field_validator("log_level")
    @classmethod
    def _valid_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.upper()
        if upper not in allowed:
            raise ValueError(f"log_level 必须是 {sorted(allowed)} 之一")
        return upper

    @field_validator("database_url")
    @classmethod
    def _valid_dialect(cls, value: str) -> str:
        supported = ("postgresql+", "mysql+", "sqlite")
        if not value.startswith(supported):
            raise ValueError(
                "DATABASE_URL 仅支持 PostgreSQL / MySQL / SQLite 连接串"
            )
        return value

    @field_validator("allow_reset")
    @classmethod
    def _reset_only_for_test_db(cls, value: bool, info: ValidationInfo) -> bool:
        """即使误把 ALLOW_RESET 写成 true，也不允许指向正式库。"""
        if not value:
            return value
        url = str(info.data.get("database_url", "")).lower()
        if not (url.startswith("sqlite") or "test" in url):
            raise ValueError(
                "ALLOW_RESET=true 仅允许 SQLite 或名称含 test 的测试数据库；"
                "正式库请保持 ALLOW_RESET=false"
            )
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_test_database(self) -> bool:
        """明确判定为测试库：SQLite 文件，或连接串中含 test。"""
        return self.is_sqlite or "test" in self.database_url.lower()

    @property
    def environment(self) -> str:
        return "test" if self.is_test_database else "production"

    @property
    def auth_enabled(self) -> bool:
        return bool(self.api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """单例配置；首次调用即完成环境变量读取与校验。"""
    return Settings()
