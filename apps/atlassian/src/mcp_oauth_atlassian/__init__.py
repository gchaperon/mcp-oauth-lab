def main() -> None:
    from mcp_oauth_atlassian.server import mcp

    mcp.run(transport="http")
