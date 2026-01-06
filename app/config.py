from __future__ import annotations
from pydantic import BaseSettings, Field


class Settings(BaseSettings):
    # Jira
    JIRA_BASE_URL: str
    JIRA_EMAIL: str
    JIRA_API_TOKEN: str
    JIRA_PROJECT_KEY: str
    BUG_SINCE_DATE: str

    # DB
    DB_HOST: str = Field('db')
    DB_PORT: int = Field(5432)
    DB_NAME: str = Field('jira_metrics')
    DB_USER: str = Field('jira_admin')
    DB_PASSWORD: str = Field('jira_admin_pass')

    # Logging
    ETL_LOG_LEVEL: str = Field('INFO')

    class Config:
        env_file = '.env'

    @property
    def DATABASE_DSN(self) -> str:
        return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

settings = Settings()
