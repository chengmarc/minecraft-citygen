"""The failures of a run that the user can do something about."""

from __future__ import annotations


class RunFailure(RuntimeError):
    """A failure the page words by its ``code``, in the user's language, with ``detail`` for its ``{detail}`` if it names
    one. The message is the same thing in English."""

    def __init__(self, code, message, detail=None):
        super().__init__(message)
        self.code = code
        self.detail = detail
