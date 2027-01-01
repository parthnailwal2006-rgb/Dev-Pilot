from cryptography.fernet import Fernet
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized validated configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    frontend_origin: str = "http://localhost:5173"
    trust_proxy_headers: bool = False
    trusted_proxy_hops: int = Field(default=1, ge=1)

    # Neon PostgreSQL (SSL required in production)
    database_url: str = Field(min_length=1)
    db_pool_min_size: int = Field(default=1, ge=1)
    db_pool_max_size: int = Field(default=10, ge=1)

    # Bounded wall-clock retry budget and per-request timeout for LLM/embedding invocations
    llm_max_retry_seconds: float = Field(default=60.0, gt=0)
    llm_request_timeout_seconds: float = Field(default=60.0, gt=0)
    # Embeddings run in background indexing with no fallback provider; pace under Gemini's 100/min free-tier cap.
    embedding_max_retry_seconds: float = Field(default=300.0, gt=0)
    embedding_rpm_limit: int = Field(default=90, ge=1)

    # Auth & Session (single-user allowlist)
    session_secret: str = Field(min_length=1)
    token_encryption_key: str = Field(min_length=1)
    github_client_id: str = Field(min_length=1)
    github_client_secret: str = Field(min_length=1)
    github_oauth_redirect_uri: str = "http://localhost:8000/api/auth/callback"
    allowed_github_user_id: int

    # Local Execution Agent WebSocket auth (ADR-002)
    runner_auth_token: str = Field(min_length=1)

    # Free-tier LLM API keys (ADR-004)
    groq_api_key: str | None = None
    nvidia_api_key: str | None = None
    gemini_api_key: str | None = None
    openrouter_api_key: str | None = None

    # Centralized model registry (never hardcoded in agents)
    gemini_embedding_model: str = "text-embedding-004"

    # Groq free plan limits (aligned with dashboard: 10 RPM / 100 RPD per model)
    groq_account_rpm_limit: int = 30
    groq_per_model_rpm_limit: int = 10
    groq_model_fast: str = "openai/gpt-oss-20b"
    groq_model_reasoning: str = "openai/gpt-oss-120b"
    groq_model_code: str = "qwen/qwen3.8-27b"

    # NVIDIA free plan limits
    nvidia_account_rpm_limit: int = 40
    nvidia_model_1: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    nvidia_model_2: str = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"
    nvidia_model_3: str = "qwen/qwen4-35b-a3b"
    nvidia_per_model_rpm_limit: int = 13

    # OpenRouter :free fallback limits (account-wide 20 RPM, 50 RPD; resets 00:00 UTC)
    openrouter_account_rpm_limit: int = 20
    openrouter_account_rpd_limit: int = 50
    openrouter_model_code: str = "z-ai/glm-5.3:free"
    openrouter_model_reasoning_1: str = "prime-intellect/intellect-4:free"
    openrouter_model_reasoning_2: str = "nvidia/nemotron-3.5-super-vl:free"

    # LangSmith observability (backend only)
    langsmith_tracing: bool = False
    langsmith_api_key: str | None = None
    langsmith_project: str = "devpilot-ai"

    @field_validator("frontend_origin")
    @classmethod
    def validate_frontend_origin(cls, value: str) -> str:
        from urllib.parse import urlsplit

        stripped = value.strip().rstrip("/")
        parsed = urlsplit(stripped)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.path or parsed.query or parsed.fragment:
            raise ValueError("FRONTEND_ORIGIN must be a bare http(s)://host[:port] origin.")
        return stripped

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped.startswith(("postgresql://", "postgres://")):
            raise ValueError("DATABASE_URL must use postgresql:// or postgres:// scheme.")
        return stripped

    @field_validator("token_encryption_key")
    @classmethod
    def validate_fernet_key(cls, value: str) -> str:
        stripped = value.strip()
        try:
            Fernet(stripped.encode("utf-8"))
        except Exception as exc:
            raise ValueError(
                "TOKEN_ENCRYPTION_KEY must be a valid 32-byte url-safe base64 Fernet key."
            ) from exc
        return stripped

    @field_validator("session_secret", "github_client_id", "github_client_secret", "runner_auth_token")
    @classmethod
    def validate_non_blank_secret(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Secret configuration value must not be blank.")
        return value

    @model_validator(mode="after")
    def validate_production_secret_lengths(self) -> "Settings":
        if self.db_pool_max_size < self.db_pool_min_size:
            raise ValueError("DB_POOL_MAX_SIZE must be >= DB_POOL_MIN_SIZE.")
        if self.app_env.lower() == "production":
            if len(self.session_secret) < 32:
                raise ValueError("SESSION_SECRET must be at least 32 characters in production.")
            if len(self.runner_auth_token) < 32:
                raise ValueError("RUNNER_AUTH_TOKEN must be at least 32 characters in production.")
        return self


settings = Settings()  # type: ignore[call-arg]
