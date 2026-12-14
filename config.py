import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Config:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    database_url: str = os.getenv("DATABASE_URL", "")
    admin_ids: tuple[int, ...] = tuple(
        int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
    )
    channel_username: str = os.getenv("CHANNEL_USERNAME", "@Ishtixonkimyo")
    channel_url: str = os.getenv("CHANNEL_URL", "https://t.me/Ishtixonkimyo")
    project_name: str = os.getenv("PROJECT_NAME", "A+ PROJECT 2027")
    project_days: int = int(os.getenv("PROJECT_DAYS", "15"))
    final_question_count: int = int(os.getenv("FINAL_QUESTION_COUNT", "40"))
    lesson_weight: int = int(os.getenv("LESSON_WEIGHT", "20"))
    exam_weight: int = int(os.getenv("EXAM_WEIGHT", "80"))

config = Config()

def validate_config():
    if not config.bot_token:
        raise RuntimeError("BOT_TOKEN .env faylida ko'rsatilmagan.")
    if not config.database_url:
        raise RuntimeError("DATABASE_URL .env faylida ko'rsatilmagan.")
    if config.lesson_weight + config.exam_weight != 100:
        raise RuntimeError("LESSON_WEIGHT va EXAM_WEIGHT yig'indisi 100 bo'lishi kerak.")
    if config.final_question_count != 40:
        # This project specification is explicitly 40 questions; changing it is allowed,
        # but the admin exam upload must contain at least the configured number.
        pass
