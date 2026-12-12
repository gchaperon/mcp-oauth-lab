# mcp-oauth-lab

Playground for putting different identity providers in front of an MCP server using
[fastmcp](https://gofastmcp.com)'s **OAuth proxy** pattern.

## Why a proxy?

MCP clients expect an OAuth server with Dynamic Client Registration (DCR). Most IdPs
(Entra ID, Atlassian, GitHub, Google…) don't offer DCR; you register one app by hand and
get a fixed client id/secret. `OAuthProxy` bridges the two:

```
MCP client ──DCR / authorize / token──▶ OAuthProxy (this server) ──real OAuth──▶ IdP
           ◀── proxy-issued JWT ───────                          ◀─ upstream tokens ─
```

- Clients register with the proxy dynamically; the proxy uses your single registered app upstream.
- The proxy stores the upstream tokens (encrypted) and gives the client its own JWT.
- On each request, it swaps that JWT back for the upstream token and checks it with a
  `TokenVerifier`. In tools, `get_access_token().token` is the upstream token, so tools can
  call the IdP's APIs as the user.

## Providers

| name        | how                                                | provider tools                         |
|-------------|----------------------------------------------------|----------------------------------------|
| `azure`     | fastmcp built-in `AzureProvider` + OBO for Graph   | `graph_me`                             |
| `atlassian` | custom `OAuthProxy` + `/me`-based `TokenVerifier`  | `jira_sites`, `jira_search`, `jira_issue` |

Every provider also gets `whoami`, which dumps the verified identity.
Setup notes for each IdP app registration are in the module docstrings:
[`azure.py`](src/mcp_oauth_lab/providers/azure.py), [`atlassian.py`](src/mcp_oauth_lab/providers/atlassian.py).

### Adding a provider

1. Create `src/mcp_oauth_lab/providers/<name>.py` with a class that has `name`,
   `build_auth(server_settings) -> AuthProvider` and `register_tools(mcp)` (see `providers/base.py`).
2. Register it in `PROVIDERS` in `providers/__init__.py`.
3. Use a fastmcp built-in if there is one (`fastmcp.server.auth.providers.*`); otherwise
   configure `OAuthProxy` with the upstream endpoints and a `TokenVerifier`
   (`JWTVerifier` when the IdP publishes a JWKS, a custom API-call verifier when its tokens are opaque).
   For OIDC providers, `fastmcp.server.auth.oidc_proxy.OIDCProxy` can discover the endpoints for you.

## Running

```sh
cp .env.example .env   # fill in the provider you want
uv sync
uv run mcp-oauth-lab --provider azure      # or atlassian
```

The MCP endpoint is `http://localhost:8000/mcp`. Register `http://localhost:8000/auth/callback`
as the redirect URI in the IdP app.

Try it from a client, e.g. Claude Code:

```sh
claude mcp add --transport http oauth-lab http://localhost:8000/mcp
```

or with the fastmcp client:

```python
import asyncio
from fastmcp import Client

async def main():
    async with Client("http://localhost:8000/mcp", auth="oauth") as c:
        print(await c.call_tool("whoami"))

asyncio.run(main())
```
