"""Errors shared by the provider adapters."""


class ProviderNotConfigured(RuntimeError):
    """A required API key is missing. The message is safe to show to the user (it names the .env variable)."""
