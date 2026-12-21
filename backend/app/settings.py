import os
from pydantic_settings import BaseSettings
from typing import Optional
from .utils.aws_secrets import aws_secrets

REQUIRED_SETTINGS = [
    "database_user",
    "database_password",
    "database_host",
    "database_name",
    "secret_key",
    "anthropic_api_key",
]


class Settings(BaseSettings):
    # Environment detection
    environment: str = os.getenv("ENVIRONMENT", "dev")
    use_aws_secrets: bool = os.getenv("USE_AWS_SECRETS", "false").lower() == "true"
    
    # Database configuration
    database_user: Optional[str] = None
    database_password: Optional[str] = None
    database_host: Optional[str] = None
    database_port: Optional[str] = None
    database_name: Optional[str] = None

    # JWT configuration
    secret_key: Optional[str] = None
    algorithm: str = 'HS256'
    access_token_expire_minutes: int = 120

    # SMTP configuration
    smtp_server: Optional[str] = None
    smtp_port: Optional[str] = None
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None

    # Google Drive configuration
    google_service_account_file: Optional[str] = None
    google_drive_folder_id: Optional[str] = None

    # Anthropic configuration
    anthropic_api_key: Optional[str] = None
    llm_name: Optional[str] = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._load_configuration()

    def _config_value(self, key: str, secret_type: str, default=None, dev_default=None):
        value = aws_secrets.get_config_value(key, secret_type=secret_type)
        if value not in (None, ""):
            return value
        if self.environment == "dev" and dev_default is not None:
            return dev_default
        return default

    def _load_configuration(self):
        """Load configuration from AWS Secrets Manager or environment variables"""
        # Database configuration
        self.database_user = self._config_value("database_user", "database", dev_default="ai-paws")
        self.database_password = self._config_value("database_password", "database", dev_default="pawsword123")
        self.database_host = self._config_value("database_host", "database", dev_default="ai-paws-db")
        self.database_port = self._config_value("database_port", "database", default="5432")
        self.database_name = self._config_value("database_name", "database", dev_default="ai-paws")

        # JWT configuration
        self.secret_key = self._config_value("secret_key", "application", dev_default="1234567890")
        self.algorithm = self._config_value("algorithm", "application", default="HS256")
        self.access_token_expire_minutes = int(self._config_value("access_token_expire_minutes", "application", default="60"))

        # SMTP configuration
        self.smtp_server = self._config_value("smtp_server", "smtp", default="")
        self.smtp_port = self._config_value("smtp_port", "smtp", default="")
        self.smtp_username = self._config_value("smtp_username", "smtp", default="")
        self.smtp_password = self._config_value("smtp_password", "smtp", default="")

        # Google Drive configuration
        self.google_service_account_file = self._config_value("google_service_account_file", "google", default="")
        self.google_drive_folder_id = self._config_value("google_drive_folder_id", "google", default="")

        # Anthropic configuration
        self.anthropic_api_key = self._config_value("anthropic_api_key", "anthropic")
        self.llm_name = self._config_value("llm_name", "anthropic", default="claude-opus-5-5")

        missing = [key for key in REQUIRED_SETTINGS if not getattr(self, key)]
        if missing and self.environment != "dev":
            raise RuntimeError(
                f"Missing required settings for environment '{self.environment}': {', '.join(missing)}"
            )

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
