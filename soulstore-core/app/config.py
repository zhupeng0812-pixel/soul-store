from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "SoulStore Core"
    debug: bool = True

    database_url: str = "postgresql+asyncpg://soulstore:soulstore_dev@localhost:5432/soulstore"

    jwt_secret: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    superadmin_username: str = "admin"
    superadmin_password: str = "admin123"

    # SSH 凭证加密密钥（32 字节 base64），用于 ECS SSH 密码/私钥加密存储
    ecs_credential_encryption_key: str = ""

    # Bridge plugin 连接 Core 所用的公网 WS 地址
    bridge_ws_url: str = "ws://localhost:8000/api/v1/bridge/ws"

    model_config = {"env_prefix": "SOULSTORE_"}


settings = Settings()
