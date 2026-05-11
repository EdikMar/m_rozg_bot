from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки приложения"""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )

    BOT_TOKEN: str = Field(..., description="Токен Telegram бота")

    SUPABASE_URL: str = Field(..., description="URL проекта Supabase (https://...supabase.co)")
    SUPABASE_KEY: str = Field(
        ...,
        description="Ключ API: для серверного бота обычно service_role из Settings → API",
    )

    ADMIN_IDS: str = Field(..., description="Список ID администраторов через запятую")

    WEBHOOK_URL: str = Field(default="", description="URL вебхука для production")

    ENVIRONMENT: str = Field(default="local", description="Окружение (local/production)")

    @property
    def admin_ids_list(self) -> List[int]:
        return [int(x.strip()) for x in self.ADMIN_IDS.split(",") if x.strip().isdigit()]

    @property
    def is_webhook_mode(self) -> bool:
        return bool(self.WEBHOOK_URL and self.WEBHOOK_URL.strip())


settings = Settings()
