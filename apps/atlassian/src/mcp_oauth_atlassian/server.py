"""MCP server for Jira, protected by Atlassian OAuth 2.0 (3LO) through fastmcp's ``OAuthProxy``.

fastmcp has no built-in Atlassian provider, so this configures ``OAuthProxy``
directly, as https://gofastmcp.com/servers/auth/oauth-proxy describes for any
provider: the upstream endpoints, the app's credentials, and a ``TokenVerifier``
for Atlassian's tokens.

Atlassian specifics (https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/):
- The authorize request needs ``audience=api.atlassian.com`` and ``prompt=consent``.
- No OIDC and no JWKS: tokens can't be validated locally, so the verifier calls
  ``GET https://api.atlassian.com/me`` (scope ``read:me``), the same way
  fastmcp's ``GitHubTokenVerifier`` calls GitHub's ``/user``.
- Refresh tokens need ``offline_access``.
- Jira is called through ``https://api.atlassian.com/ex/jira/<cloud-id>/...``;
  the cloud ids come from ``/oauth/token/accessible-resources``.
"""

import httpx2
from fastmcp import FastMCP
from fastmcp.dependencies import CurrentAccessToken
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, OAuthProxy, TokenVerificationError, TokenVerifier
from fastmcp.utilities.logging import get_logger

from mcp_oauth_atlassian.config import Settings

logger = get_logger(__name__)

# Must all be enabled on the app in the Atlassian developer console.
SCOPES = ["read:me", "read:jira-work", "read:jira-user", "offline_access"]


class AtlassianTokenVerifier(TokenVerifier):
    """Verifies an Atlassian access token by calling ``/me``.

    ``/me`` proves the token is live and says who the user is, but not which
    scopes were granted. Inside the proxy this verifier only sees tokens the
    proxy obtained itself with ``SCOPES``, so a token that passes ``/me`` is
    reported as carrying them. Don't use it standalone for arbitrary tokens.
    """

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            async with httpx2.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    "https://api.atlassian.com/me",
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                )
        except httpx2.RequestError as e:
            raise TokenVerificationError(f"Atlassian unreachable: {e}") from e

        if resp.status_code == 429 or resp.status_code >= 500:
            raise TokenVerificationError(f"Atlassian verification unavailable: HTTP {resp.status_code}")
        if resp.status_code != 200:
            logger.debug("Atlassian /me rejected token: %d %s", resp.status_code, resp.text[:200])
            return None

        me = resp.json()
        return AccessToken(
            token=token,
            client_id=me["account_id"],
            subject=me["account_id"],
            scopes=list(self.required_scopes or []),
            expires_at=None,
            claims={
                "account_id": me["account_id"],
                "email": me.get("email"),
                "name": me.get("name"),
                "nickname": me.get("nickname"),
                "picture": me.get("picture"),
            },
        )


settings = Settings()  # type: ignore[call-arg]

auth = OAuthProxy(
    upstream_authorization_endpoint="https://auth.atlassian.com/authorize",
    upstream_token_endpoint="https://auth.atlassian.com/oauth/token",
    upstream_client_id=settings.client_id,
    upstream_client_secret=settings.client_secret,
    token_verifier=AtlassianTokenVerifier(required_scopes=SCOPES),
    base_url="http://localhost:8000",
    # Atlassian's docs send the client credentials in the request body.
    token_endpoint_auth_method="client_secret_post",
    extra_authorize_params={"audience": "api.atlassian.com", "prompt": "consent"},
    # Atlassian documents neither PKCE nor RFC 8707 resource indicators. The
    # proxy still enforces PKCE between the MCP client and itself.
    forward_pkce=False,
    forward_resource=False,
)

mcp = FastMCP(name="mcp-oauth-atlassian", auth=auth)


# In tools, the injected AccessToken is the one AtlassianTokenVerifier returned:
# `.token` is the user's Atlassian access token (the proxy swaps its own JWT for
# it), so tools call Atlassian's APIs with it directly.


@mcp.tool
def whoami(token: AccessToken = CurrentAccessToken()) -> dict:
    """Show the authenticated Atlassian user, as returned by /me."""
    return {**token.claims, "scopes": token.scopes}


@mcp.tool
async def jira_sites(token: AccessToken = CurrentAccessToken()) -> list:
    """List the Atlassian sites (cloud ids) this user granted access to."""
    async with httpx2.AsyncClient(timeout=15) as client:
        resp = await client.get(
            "https://api.atlassian.com/oauth/token/accessible-resources",
            headers={"Authorization": f"Bearer {token.token}", "Accept": "application/json"},
        )
        resp.raise_for_status()
        return resp.json()


@mcp.tool
async def jira_search(
    cloud_id: str,
    jql: str,
    max_results: int = 20,
    token: AccessToken = CurrentAccessToken(),
) -> dict:
    """Search Jira issues with JQL on the given site (cloud id from jira_sites).

    The JQL must include at least one search condition: Jira rejects queries
    that are only an ORDER BY. Example: "project = ABC AND updated >= -7d ORDER BY updated DESC".
    """
    async with httpx2.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3/search/jql",
            params={"jql": jql, "maxResults": max_results, "fields": "summary,status,assignee,updated"},
            headers={"Authorization": f"Bearer {token.token}", "Accept": "application/json"},
        )
        if resp.is_error:
            # Pass Jira's reason (e.g. invalid JQL) on to the client.
            raise ToolError(f"Jira returned HTTP {resp.status_code}: {resp.text[:1000]}")
        return resp.json()
