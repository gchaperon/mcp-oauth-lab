"""Entra app credentials, read from the environment or a ``.env`` in the working directory."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AZURE_", env_file=".env", extra="ignore")

    client_id: str
    client_secret: str
    # A tenant GUID, or "organizations" / "consumers" for multi-tenant apps.
    tenant_id: str
