# mcp-oauth-lab

Exploration of fastmcp's OAuth proxy pattern (`fastmcp.server.auth.OAuthProxy`) with
different identity providers in front of one MCP server.

- Run: `uv run mcp-oauth-lab --provider <name>` (settings from env / `.env`, see `.env.example`).
- Providers live in `src/mcp_oauth_lab/providers/`, one module each, implementing the
  `Provider` protocol in `providers/base.py`, registered in `providers/__init__.py`.
- Prefer fastmcp's built-in provider when one exists (e.g. `AzureProvider`); otherwise
  subclass/configure `OAuthProxy` with a custom `TokenVerifier` (see `atlassian.py`).
- Inside tools, `get_access_token().token` is the *upstream* IdP token (the proxy swaps its
  own JWT for it), so tools can call the IdP's APIs directly.
- fastmcp moves fast: check the installed source under `.venv/.../fastmcp/server/auth/`
  rather than relying on memory.
