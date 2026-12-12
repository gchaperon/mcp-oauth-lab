"""The contract every identity-provider plugin implements.

A provider is two things:

1. ``build_auth``: an ``AuthProvider`` for fastmcp. For the OAuth proxy pattern
   that is an ``OAuthProxy`` (or a subclass such as fastmcp's built-in
   ``AzureProvider``), which fronts an IdP that does not support Dynamic Client
   Registration with a DCR-compliant facade that MCP clients understand.
2. ``register_tools``: tools that only make sense for this provider, usually
   calling the provider's API with the user's upstream token.
"""

from typing import Protocol

from fastmcp import FastMCP
from fastmcp.server.auth import AuthProvider

from mcp_oauth_lab.config import ServerSettings


class Provider(Protocol):
    name: str

    def build_auth(self, server: ServerSettings) -> AuthProvider: ...

    def register_tools(self, mcp: FastMCP) -> None: ...
