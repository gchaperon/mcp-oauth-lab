import argparse

from mcp_oauth_lab.config import ServerSettings
from mcp_oauth_lab.providers import PROVIDERS


def main() -> None:
    parser = argparse.ArgumentParser(description="MCP server behind a fastmcp OAuth proxy")
    parser.add_argument("--provider", choices=sorted(PROVIDERS), help="overrides AUTH_PROVIDER")
    args = parser.parse_args()

    settings = ServerSettings()
    if args.provider:
        settings.auth_provider = args.provider

    from mcp_oauth_lab.server import build_server

    build_server(settings).run(transport="http", host=settings.host, port=settings.port)
