"""Atlassian (Jira Cloud) via OAuth 2.0 (3LO), using a hand-rolled ``OAuthProxy``.

fastmcp has no built-in Atlassian provider, so this module is the "bring your own
IdP" example: give ``OAuthProxy`` the upstream endpoints plus a ``TokenVerifier``
that knows how to check the IdP's tokens.

Atlassian quirks handled here:
- The authorize request needs ``audience=api.atlassian.com`` and ``prompt=consent``.
- Access tokens can't be verified offline (no public JWKS), so the verifier calls
  ``GET https://api.atlassian.com/me`` (needs the ``read:me`` scope), like
  fastmcp's GitHub verifier does with ``/user``.
- Refresh tokens are only issued with the ``offline_access`` scope.
- API calls go through ``https://api.atlassian.com/ex/jira/<cloud-id>/...``; the
  cloud id comes from ``/oauth/token/accessible-resources``.

App setup (https://developer.atlassian.com/console/myapps/ -> Create -> OAuth 2.0):
- Authorization: callback URL ``<BASE_URL>/auth/callback``
- Permissions: add "User identity API" (read:me) and "Jira API"
  (read:jira-work, read:jira-user)
- Settings: copy client id and secret
"""

import httpx
from fastmcp import FastMCP
from fastmcp.server.auth import OAuthProxy, TokenVerificationError, TokenVerifier
from fastmcp.server.auth.auth import AccessToken
from fastmcp.server.dependencies import get_access_token
from fastmcp.utilities.logging import get_logger
from pydantic_settings import BaseSettings, SettingsConfigDict

from mcp_oauth_lab.config import ServerSettings

logger = get_logger(__name__)

AUTHORIZE_URL = "https://auth.atlassian.com/authorize"
TOKEN_URL = "https://auth.atlassian.com/oauth/token"
API = "https://api.atlassian.com"


class AtlassianSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ATLASSIAN_", env_file=".env", extra="ignore")

    client_id: str
    client_secret: str
    scopes: list[str] = ["read:me", "read:jira-work", "read:jira-user", "offline_access"]


class AtlassianTokenVerifier(TokenVerifier):
    """Verifies an Atlassian access token by calling ``/me``.

    ``/me`` proves the token is live and tells us who the user is, but not which
    scopes were granted. Atlassian's consent screen is all-or-nothing, and inside
    the proxy this verifier only ever sees tokens the proxy obtained itself with
    the configured scopes, so a token that passes ``/me`` is reported as carrying
    those scopes. Don't reuse this verifier standalone for arbitrary tokens.
    """

    def __init__(self, *, required_scopes: list[str], timeout_seconds: int = 10):
        super().__init__(required_scopes=required_scopes)
        self.timeout_seconds = timeout_seconds

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    f"{API}/me",
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                )
        except httpx.RequestError as e:
            raise TokenVerificationError(f"Atlassian unreachable: {e}") from e

        if resp.status_code >= 500 or resp.status_code == 429:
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
                "sub": me["account_id"],
                "email": me.get("email"),
                "name": me.get("name"),
                "nickname": me.get("nickname"),
                "picture": me.get("picture"),
            },
        )


def build_atlassian_proxy(
    *, client_id: str, client_secret: str, scopes: list[str], server: ServerSettings
) -> OAuthProxy:
    return OAuthProxy(
        upstream_authorization_endpoint=AUTHORIZE_URL,
        upstream_token_endpoint=TOKEN_URL,
        upstream_client_id=client_id,
        upstream_client_secret=client_secret,
        token_verifier=AtlassianTokenVerifier(required_scopes=scopes),
        base_url=server.base_url,
        token_endpoint_auth_method="client_secret_post",
        extra_authorize_params={"audience": "api.atlassian.com", "prompt": "consent"},
        # Atlassian doesn't document PKCE or RFC 8707 resource indicators; don't
        # send params it may reject. The proxy still does PKCE with the MCP client.
        forward_pkce=False,
        forward_resource=False,
        jwt_signing_key=server.jwt_signing_key,
        require_authorization_consent=server.require_consent,
    )


async def _atlassian_get(path: str, params: dict | None = None) -> dict | list:
    """GET an Atlassian API path with the signed-in user's upstream token."""
    token = get_access_token()
    if token is None:
        raise RuntimeError("Not authenticated")
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{API}{path}",
            params=params,
            headers={"Authorization": f"Bearer {token.token}", "Accept": "application/json"},
        )
        resp.raise_for_status()
        return resp.json()


class AtlassianJiraProvider:
    name = "atlassian"

    def build_auth(self, server: ServerSettings) -> OAuthProxy:
        cfg = AtlassianSettings()  # type: ignore[call-arg]
        return build_atlassian_proxy(
            client_id=cfg.client_id,
            client_secret=cfg.client_secret,
            scopes=cfg.scopes,
            server=server,
        )

    def register_tools(self, mcp: FastMCP) -> None:
        @mcp.tool
        async def jira_sites() -> list:
            """List the Atlassian sites (cloud ids) this user granted access to."""
            return await _atlassian_get("/oauth/token/accessible-resources")  # type: ignore[return-value]

        @mcp.tool
        async def jira_search(cloud_id: str, jql: str, max_results: int = 20) -> dict:
            """Search Jira issues with JQL on the given site (see jira_sites)."""
            return await _atlassian_get(  # type: ignore[return-value]
                f"/ex/jira/{cloud_id}/rest/api/3/search/jql",
                {"jql": jql, "maxResults": max_results, "fields": "summary,status,assignee,updated"},
            )

        @mcp.tool
        async def jira_issue(cloud_id: str, issue_key: str) -> dict:
            """Get one Jira issue by key, e.g. PROJ-123."""
            return await _atlassian_get(f"/ex/jira/{cloud_id}/rest/api/3/issue/{issue_key}")  # type: ignore[return-value]
