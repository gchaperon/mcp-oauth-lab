"""Microsoft Entra ID (Azure AD), using fastmcp's built-in ``AzureProvider``.

``AzureProvider`` is an ``OAuthProxy`` subclass. The access token it gets back is
issued for *your* API (``api://<client-id>``), not for Microsoft Graph, so to
call Graph on the user's behalf we use the On-Behalf-Of flow (``EntraOBOToken``).

App registration checklist (Azure portal -> App registrations):
- Platform "Web", redirect URI: ``<BASE_URL>/auth/callback``
- Expose an API: set the Application ID URI (default ``api://<client-id>``)
  and add a scope, e.g. ``mcp.access`` -> AZURE_REQUIRED_SCOPES
- Manifest: ``"requestedAccessTokenVersion": 2``
- Certificates & secrets: create a client secret
- API permissions: Microsoft Graph ``User.Read`` (delegated) for the graph tool
"""

import httpx
from fastmcp import FastMCP
from fastmcp.server.auth.providers.azure import AzureProvider, EntraOBOToken
from pydantic_settings import BaseSettings, SettingsConfigDict

from mcp_oauth_lab.config import ServerSettings


class AzureSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AZURE_", env_file=".env", extra="ignore")

    client_id: str
    client_secret: str
    # A tenant GUID, or "organizations" / "consumers" for multi-tenant apps.
    tenant_id: str
    # Scope names from "Expose an API", without the api://... prefix.
    required_scopes: list[str] = ["mcp.access"]
    # Full-form upstream scopes (e.g. Graph). Not prefixed, not enforced.
    additional_scopes: list[str] = ["User.Read", "openid", "profile", "email", "offline_access"]


class AzureEntraProvider:
    name = "azure"

    def build_auth(self, server: ServerSettings) -> AzureProvider:
        cfg = AzureSettings()  # type: ignore[call-arg]
        return AzureProvider(
            client_id=cfg.client_id,
            client_secret=cfg.client_secret,
            tenant_id=cfg.tenant_id,
            required_scopes=cfg.required_scopes,
            additional_authorize_scopes=cfg.additional_scopes,
            base_url=server.base_url,
            jwt_signing_key=server.jwt_signing_key,
            require_authorization_consent=server.require_consent,
        )

    def register_tools(self, mcp: FastMCP) -> None:
        @mcp.tool
        async def graph_me(
            graph_token: str = EntraOBOToken(["https://graph.microsoft.com/User.Read"]),
        ) -> dict:
            """Get the signed-in user's Microsoft Graph profile (via On-Behalf-Of)."""
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    "https://graph.microsoft.com/v1.0/me",
                    headers={"Authorization": f"Bearer {graph_token}"},
                )
                resp.raise_for_status()
                return resp.json()
