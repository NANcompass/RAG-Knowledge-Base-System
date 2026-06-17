"""
Application configuration using environment variables
所有配置从 .env 文件读取，代码中不包含任何默认连接信息
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from .env file"""

    # Application
    APP_NAME: str
    APP_VERSION: str
    APP_PORT: int
    DEBUG: bool

    # Elasticsearch Configuration - 全部从 .env 读取
    ES_HOST: str
    ES_PORT: int
    ES_USER: Optional[str] = None
    ES_PASSWORD: Optional[str] = None
    ES_INDEX: str

    # Milvus Configuration - 全部从 .env 读取
    MILVUS_HOST: str
    MILVUS_PORT: int
    MILVUS_COLLECTION: str
    MILVUS_USER: Optional[str] = None
    MILVUS_PASSWORD: Optional[str] = None

    # MySQL Configuration - 全部从 .env 读取
    MYSQL_HOST: str
    MYSQL_PORT: int
    MYSQL_USER: str
    MYSQL_PASSWORD: str
    MYSQL_DATABASE: str

    # Embedding Service (for testing only)
    EMBEDDING_URL: str
    EMBEDDING_MODEL: str

    # Vector dimension
    VECTOR_DIMENSION: int

    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()