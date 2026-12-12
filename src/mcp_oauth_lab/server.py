from fastmcp import FastMCP
from fastmcp.server.dependencies import get_access_token

from mcp_oauth_lab.config import ServerSettings
from mcp_oauth_lab.providers import get_provider


def build_server(settings: ServerSettings) -> FastMCP:
    provider = get_provider(settings.auth_provider)
    mcp = FastMCP(name=f"mcp-oauth-lab ({provider.name})", auth=provider.build_auth(settings))

    @mcp.tool
    def whoami() -> dict:
        """Show who the MCP server thinks you are, from the verified upstream token."""
        token = get_access_token()
        if token is None:
            return {"authenticated": False}
        return {
            "provider": provider.name,
            "subject": token.subject,
            "scopes": token.scopes,
            "expires_at": token.expires_at,
            "claims": token.claims,
        }

    provider.register_tools(mcp)
    return mcp
