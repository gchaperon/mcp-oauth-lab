# mcp-oauth-lab

Playground for putting different identity providers in front of an MCP server using
[fastmcp](https://gofastmcp.com)'s **OAuth proxy** pattern. Each provider is its own
app under `apps/`, so each integration can be explored on its own.

## Why a proxy?

MCP clients expect an OAuth server that supports Dynamic Client Registration (DCR).
Most identity providers (Entra ID, Atlassian, GitHub, Google…) don't: you register one
app by hand and get a fixed client id and secret. `OAuthProxy` bridges the two:

```
MCP client ──DCR / authorize / token──▶ OAuthProxy (the app) ──real OAuth──▶ IdP
           ◀── proxy-issued JWT ───────                      ◀─ upstream tokens ─
```

The proxy stores the upstream tokens (encrypted) and gives the client its own JWT. On
each request it swaps that JWT back for the upstream token and validates it, so in tools
`get_access_token()` describes the upstream token.

## Apps

| app                           | provider          | how                                          |
|-------------------------------|-------------------|----------------------------------------------|
| [`apps/azure`](apps/azure)    | Microsoft Entra ID | fastmcp's built-in `AzureProvider` |
| [`apps/atlassian`](apps/atlassian) | Atlassian (Jira Cloud) | generic `OAuthProxy` + `/me`-based `TokenVerifier` |

The repo is a [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/):
one lockfile and venv, one package per app. To add an app, create `apps/<name>/` with its
own `pyproject.toml` and run `uv sync --all-packages`.

```sh
uv sync --all-packages
cd apps/azure && cp .env.example .env   # fill it in
uv run mcp-oauth-azure                  # or: cd apps/atlassian && uv run mcp-oauth-atlassian
```

Every app listens on `http://localhost:8000/mcp`, so run one at a time.
