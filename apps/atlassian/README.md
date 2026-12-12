# mcp-oauth-atlassian

MCP server for Jira, protected by Atlassian OAuth 2.0 (3LO). fastmcp has no built-in
Atlassian provider, so `server.py` configures the generic
[`OAuthProxy`](https://gofastmcp.com/servers/auth/oauth-proxy) directly:

- upstream endpoints `https://auth.atlassian.com/authorize` and `/oauth/token`, with
  `audience=api.atlassian.com` and `prompt=consent` on the authorize request;
- client credentials in the request body (`client_secret_post`); no PKCE or RFC 8707
  `resource` sent upstream, since Atlassian documents neither (the proxy still enforces
  PKCE with MCP clients);
- `AtlassianTokenVerifier`: Atlassian has no OIDC and no JWKS, so tokens are checked by
  calling `GET https://api.atlassian.com/me`, like fastmcp's `GitHubTokenVerifier` does
  with GitHub's `/user`.

## Tools

The tools get the user's Atlassian token injected with `CurrentAccessToken()` and call
Atlassian's APIs with it directly.

- `whoami`: the signed-in Atlassian account, from `/me`.
- `jira_sites`: the sites the user granted access to, with their cloud ids.
- `jira_search(cloud_id, jql, max_results=20)`: JQL search on one site. The JQL needs at
  least one condition: a bare `ORDER BY ...` gets 400 Bad Request.

The server needs two values from an Atlassian app:

| `.env` variable           | where it comes from               |
|---------------------------|-----------------------------------|
| `ATLASSIAN_CLIENT_ID`     | app → **Settings** → Client ID    |
| `ATLASSIAN_CLIENT_SECRET` | app → **Settings** → Secret       |

Two more values are hardcoded in `server.py` and must match the app:
`base_url="http://localhost:8000"` (so the callback URL is
`http://localhost:8000/auth/callback`) and
`SCOPES = ["read:me", "read:jira-work", "read:jira-user", "offline_access"]`.

## Atlassian app setup

You need a Jira Cloud site to use the Jira tools. A free one from
https://www.atlassian.com/software/jira/free works.

### 1. Create the app

1. Open the [developer console](https://developer.atlassian.com/console/myapps/).
2. **Create → OAuth 2.0 integration**.
3. **Name**: anything, e.g. `mcp-oauth-lab`. Accept the terms, **Create**.

### 2. Add permissions

In the app's sidebar, **Permissions**:

1. **User identity API** → **Add**, then **Configure**: make sure **View active user
   profile** (`read:me`) is selected.
2. **Jira API** → **Add**, then **Configure → Edit Scopes**. On the **Classic scopes**
   tab select **View Jira issue data** (`read:jira-work`) and **View user profiles**
   (`read:jira-user`). **Save**.

`offline_access` (refresh tokens) is not configured in the console; the server requests
it at login.

### 3. Set the callback URL

**Authorization** → **OAuth 2.0 (3LO)** → **Add** (or **Configure**):

- **Callback URL**: `http://localhost:8000/auth/callback`
- **Save changes**.

### 4. Copy the credentials

**Settings**: copy **Client ID** → `ATLASSIAN_CLIENT_ID` and **Secret** →
`ATLASSIAN_CLIENT_SECRET`.

```sh
cp .env.example .env   # paste both values
```

Leave **Distribution** as is: the app stays private, which is enough for authorizing it
with your own account.

## Running

```sh
uv run mcp-oauth-atlassian
```

The MCP endpoint is `http://localhost:8000/mcp`. The "non-secure cookies" warning at
startup is expected on plain-http localhost.

## Testing

With the [MCP Inspector](https://github.com/modelcontextprotocol/inspector) CLI: the first
call gets a 401 and opens the browser for the login (fastmcp's consent page, then
Atlassian's consent screen, where you pick the site). The token is stored, so later calls
can reuse it.

```sh
npx @modelcontextprotocol/inspector --cli --transport http \
  --server-url http://localhost:8000/mcp --method tools/list

npx @modelcontextprotocol/inspector --cli --transport http \
  --server-url http://localhost:8000/mcp --use-stored-auth \
  --method tools/call --tool-name jira_sites

npx @modelcontextprotocol/inspector --cli --transport http \
  --server-url http://localhost:8000/mcp --use-stored-auth \
  --method tools/call --tool-name jira_search \
  --tool-arg cloud_id=<id from jira_sites> --tool-arg 'jql=updated >= -30d ORDER BY updated DESC'
```

## Troubleshooting

- **`invalid_scope` / "Client was not registered with scope mcp-access"**: the Inspector
  stores logins per server URL, and every app in this repo uses
  `http://localhost:8000/mcp`, so it reused another app's login. Add `--relogin` once to
  drop the stored login for that URL.
- **`jira_search` fails with "Jira returned HTTP 400"**: the error includes Jira's reason. The usual one is JQL with no condition (e.g. only
  `ORDER BY`). Add one, like `updated >= -30d`.
- **Callback URL mismatch at Atlassian**: the 3LO callback must be exactly
  `http://localhost:8000/auth/callback`.
