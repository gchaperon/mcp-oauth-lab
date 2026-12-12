# mcp-oauth-azure

MCP server protected by Microsoft Entra ID, using fastmcp's built-in
[`AzureProvider`](https://gofastmcp.com/integrations/azure) (an `OAuthProxy` subclass).
Its one tool, `whoami`, returns the signed-in user from the validated access token.

The server needs three values, all from an Entra app registration:

| `.env` variable       | where it comes from                                      |
|-----------------------|----------------------------------------------------------|
| `AZURE_CLIENT_ID`     | app's Overview page → **Application (client) ID**        |
| `AZURE_TENANT_ID`     | app's Overview page → **Directory (tenant) ID**          |
| `AZURE_CLIENT_SECRET` | **Certificates & secrets** → the new secret's **Value**  |

Two more values are hardcoded in `server.py` and must match the app registration:
`base_url="http://localhost:8000"` (so the redirect URI is
`http://localhost:8000/auth/callback`) and `required_scopes=["mcp-access"]`.

## Entra app registration

In the [Microsoft Entra admin center](https://entra.microsoft.com):
**Identity → Applications → App registrations**
(in the Azure portal: **Microsoft Entra ID → App registrations**).

### 1. Register the app

1. **New registration**.
2. **Name**: anything, e.g. `mcp-oauth-lab`.
3. **Supported account types**: *Accounts in this organizational directory only*
   (single tenant).
4. **Redirect URI**: platform **Web**, URI `http://localhost:8000/auth/callback`.
   It must be exactly this, and the platform must be Web (not SPA or Mobile/desktop).
5. **Register**.

### 2. Copy the IDs

On the app's **Overview** page, copy **Application (client) ID** → `AZURE_CLIENT_ID` and
**Directory (tenant) ID** → `AZURE_TENANT_ID`.

### 3. Create a client secret

1. **Certificates & secrets → Client secrets → New client secret**.
2. Add a description and an expiry, then **Add**.
3. Copy the **Value** column (not "Secret ID") → `AZURE_CLIENT_SECRET`.
   It is only shown once.

### 4. Expose an API

1. **Expose an API**.
2. Next to **Application ID URI**, click **Add** and keep the default `api://<client-id>`.
   **Save**.
3. **Add a scope**:
   - **Scope name**: `mcp-access`
   - **Who can consent**: Admins and users
   - **Admin consent display name / description**: e.g. "Access the MCP server"
   - **State**: Enabled
4. **Add scope**. It shows up as `api://<client-id>/mcp-access`.

### 5. Use v2 access tokens

1. **Manifest**.
2. Set the access token version to `2`:
   - current manifest format: `"requestedAccessTokenVersion": 2` inside `"api"`
   - legacy (AAD Graph) format: top-level `"accessTokenAcceptedVersion": 2`
3. **Save**.

fastmcp only accepts tokens with the v2 issuer
(`https://login.microsoftonline.com/<tenant>/v2.0`). With the default (v1) every MCP
request fails with 401 even though the Microsoft login succeeds.

### 6. Fill in `.env`

```sh
cp .env.example .env
```

```
AZURE_CLIENT_ID=<Application (client) ID>
AZURE_CLIENT_SECRET=<secret Value>
AZURE_TENANT_ID=<Directory (tenant) ID>
```

### Check the registration (optional)

With the [Azure CLI](https://learn.microsoft.com/cli/azure/) (`az login` first), this
read-only command shows what the server depends on:

```sh
az ad app show --id <client-id> --query "{audience:signInAudience, tokenVersion:api.requestedAccessTokenVersion, identifierUris:identifierUris, redirectUris:web.redirectUris, scopes:api.oauth2PermissionScopes[].value}"
```

Expected: `AzureADMyOrg`, `2`, `["api://<client-id>"]`,
`["http://localhost:8000/auth/callback"]`, `["mcp-access"]`.

## Running

```sh
uv run mcp-oauth-azure
```

The MCP endpoint is `http://localhost:8000/mcp`. The "non-secure cookies" warning at
startup is expected on plain-http localhost.

## Testing

With the [MCP Inspector](https://github.com/modelcontextprotocol/inspector) CLI: the first
call gets a 401, opens the browser for the login (fastmcp's consent page, then Microsoft),
and continues once you're back. The token is stored, so later calls can reuse it.

```sh
npx @modelcontextprotocol/inspector --cli --transport http \
  --server-url http://localhost:8000/mcp --method tools/list

npx @modelcontextprotocol/inspector --cli --transport http \
  --server-url http://localhost:8000/mcp --use-stored-auth \
  --method tools/call --tool-name whoami
```

`whoami` returns your `oid`, `preferred_username`, `name`, `tid`, the scopes
(`["mcp-access"]`) and the Entra token's expiry.

The web Inspector (`npx @modelcontextprotocol/inspector`, transport Streamable HTTP, URL
above) and Claude Code (`claude mcp add --transport http oauth-azure
http://localhost:8000/mcp`) work too.

## Troubleshooting

- **AADSTS50011 (redirect URI mismatch)**: the Web redirect URI must be exactly
  `http://localhost:8000/auth/callback`.
- **AADSTS65001 / AADSTS70011 (consent / invalid scope)**: check the scope is named
  `mcp-access` and the Application ID URI is `api://<client-id>`.
- **"Need admin approval"**: the tenant blocks user consent. An admin can grant it under
  **API permissions → Add a permission → My APIs → (this app) → mcp-access → Grant admin
  consent**.
- **Login succeeds but MCP requests get 401**: the access token version is not 2 (step 5).
