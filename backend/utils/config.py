"""InterviewX — Configuration"""
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    ANTHROPIC_API_KEY:    str = ""
    DID_API_KEY:          str = ""
    DID_PRESENTER_ID:     str = "amy-jcwCkr1grs"
    ELEVENLABS_API_KEY:   str = ""
    ELEVENLABS_VOICE_ID:  str = "21m00Tcm4TlvDq8ikWAM"
    DATABASE_URL:         str = "postgresql://postgres:interviewx@localhost:5432/interviewx"
    REDIS_URL:            str = "redis://localhost:6379"
    AWS_ACCESS_KEY_ID:    str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    S3_BUCKET:            str = "interviewx-recordings"
    SECRET_KEY:           str = "change-me-in-production"
    ENVIRONMENT:          str = "development"

    class Config:
        env_file = ".env"

settings = Settings()
