"""Settings shared by every provider.

Provider-specific settings live next to each provider (e.g. ``AZURE_*``,
``ATLASSIAN_*``). Everything is read from the environment or a local ``.env``.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class ServerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which identity provider to put in front of the MCP server.
    auth_provider: str = "azure"

    host: str = "127.0.0.1"
    port: int = 8000

    # Public URL of this server. The IdP redirect URI is BASE_URL + /auth/callback,
    # so it must match what you registered in the IdP app.
    base_url: str = "http://localhost:8000"

    # Secret used to sign the tokens the proxy hands to MCP clients. If unset,
    # fastmcp derives one from the upstream client secret.
    jwt_signing_key: str | None = None

    # Show the proxy's own consent screen before redirecting to the IdP.
    # Keep it on unless you know why you are turning it off.
    require_consent: bool = True
