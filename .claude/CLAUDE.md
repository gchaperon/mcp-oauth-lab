# mcp-oauth-lab

Exploration of fastmcp's OAuth proxy pattern (`fastmcp.server.auth.OAuthProxy`) with
different identity providers, one independent app per provider.

- uv workspace: the root `pyproject.toml` is virtual; each app is a package under `apps/<name>/`
  with its own `pyproject.toml`, README, `.env.example` and console script.
- Run an app from its directory (settings come from env / `.env` in the working dir):
  `cd apps/azure && uv run mcp-oauth-azure`. `uv sync --all-packages` installs every app.
- Each app is self-contained: no shared code between apps.
- Follow the fastmcp docs for each integration (https://gofastmcp.com/integrations/<provider>).
  Prefer fastmcp's built-in provider when one exists (e.g. `AzureProvider`); otherwise
  configure `OAuthProxy` with a custom `TokenVerifier`.
- In tools, inject the token with `token: AccessToken = CurrentAccessToken()`
  (`fastmcp.dependencies`; hidden from the tool schema, raises if unauthenticated) rather than
  calling `get_access_token()`. It describes the *upstream* IdP token (the proxy swaps its own
  JWT for it), so tools can call the IdP's APIs with `token.token` directly.
- fastmcp moves fast: check the installed source under `.venv/.../fastmcp/server/auth/`
  rather than relying on memory.
