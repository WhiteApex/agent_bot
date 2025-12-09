from typing import Union, List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore', case_sensitive=False)
    
    db_path: str | None = None
    BOT_TOKEN: str
    CHANNEL_ID: Union[int, str]
    ADMIN_CHAT_ID: int
    LOG_LEVEL: str = "INFO"

    # === Qtickets ===
    QTICKETS_API_TOKEN: str | None = None
    QTICKETS_SITE_HOST: str | None = None
    QTICKETS_EVENT_ID: int | None = None
    QTICKETS_SHOW_ID: int | None = None
    QTICKETS_PAYMENT_ID: int | None = None
    QTICKETS_DEFAULT_SEAT_ID: str | None = None
    QTICKETS_CURRENCY: str = "RUB"

    # === Твоя новая логика мероприятия ===
    EVENT_PAYMENT_URL: str | None = None      # ссылка на оплату 1999 ₽
    EVENT_PROMO_CODE: str = "OSOBA1999"       # промокод
    EVENT_PHOTO_ID: str | None = None        # file_id картинки анонса, если нужна

    @property
    def all_admin_ids(self) -> List[int]:
        from .repositories.sqlite_repo import repo
        db_admins = repo.get_admins()
        return [self.ADMIN_CHAT_ID] + db_admins

settings = Settings()
