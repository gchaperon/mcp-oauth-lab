"""MCP server protected by Microsoft Entra ID through fastmcp's ``AzureProvider``.

``AzureProvider`` is fastmcp's ``OAuthProxy`` preconfigured for Entra: MCP
clients register with this server dynamically (DCR), while upstream it uses the
one app you registered in Entra. Incoming tokens are Entra access tokens issued
for your API (``api://<client-id>``), validated as JWTs against the tenant's JWKS.

Follows https://gofastmcp.com/integrations/azure.

App registration checklist (Azure portal -> App registrations):
- Platform "Web", redirect URI ``http://localhost:8000/auth/callback``
- Expose an API: keep the default Application ID URI (``api://<client-id>``)
  and add a scope named ``mcp-access``
- Manifest: ``"requestedAccessTokenVersion": 2``
- Certificates & secrets: create a client secret
"""

from fastmcp import FastMCP
from fastmcp.server.auth.providers.azure import AzureProvider
from fastmcp.server.dependencies import get_access_token

from mcp_oauth_azure.config import Settings

settings = Settings()  # type: ignore[call-arg]

auth = AzureProvider(
    client_id=settings.client_id,
    client_secret=settings.client_secret,
    tenant_id=settings.tenant_id,
    base_url="http://localhost:8000",
    # The scope defined under "Expose an API", without the api://... prefix.
    required_scopes=["mcp-access"],
)

mcp = FastMCP(name="mcp-oauth-azure", auth=auth)


@mcp.tool
def whoami() -> dict:
    """Show the authenticated Entra user, from the validated access token."""
    token = get_access_token()
    if token is None:
        return {"authenticated": False}
    return {
        "azure_id": token.claims.get("oid"),
        "username": token.claims.get("preferred_username"),
        "name": token.claims.get("name"),
        "tenant_id": token.claims.get("tid"),
        "scopes": token.scopes,
        "expires_at": token.expires_at,
    }
