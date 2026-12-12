def main() -> None:
    from mcp_oauth_azure.server import mcp

    mcp.run(transport="http")
