"""Registry of identity providers.

To add one: create ``providers/<name>.py`` with a class implementing
``Provider`` (see ``base.py``) and add it to ``PROVIDERS`` below.
"""

from collections.abc import Callable

from mcp_oauth_lab.providers.base import Provider


def _azure() -> Provider:
    from mcp_oauth_lab.providers.azure import AzureEntraProvider

    return AzureEntraProvider()


def _atlassian() -> Provider:
    from mcp_oauth_lab.providers.atlassian import AtlassianJiraProvider

    return AtlassianJiraProvider()


# Lazy factories so a provider's settings are only validated when it is picked.
PROVIDERS: dict[str, Callable[[], Provider]] = {
    "azure": _azure,
    "atlassian": _atlassian,
}


def get_provider(name: str) -> Provider:
    try:
        return PROVIDERS[name]()
    except KeyError:
        raise SystemExit(
            f"Unknown provider {name!r}. Available: {', '.join(sorted(PROVIDERS))}"
        ) from None
