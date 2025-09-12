from __future__ import annotations

from enum import Enum, auto


class MessageType(Enum):
    """Envelope types for app ⇄ extension messages (MV3 + native host)."""

    HANDSHAKE = auto()
    CAPABILITIES = auto()

    PROMPT_BEGIN = auto()
    PROMPT_CHUNK = auto()
    PROMPT_END = auto()

    STREAM_OPEN = auto()
    STREAM_DELTA = auto()
    STREAM_COMPLETE = auto()

    ERROR = auto()
    CANCEL = auto()
    DIAG = auto()


# Reserved keys commonly present in message payloads (for documentation only)
HEADER_SESSION_ID = "sessionId"
HEADER_PROVIDER = "provider"
HEADER_TAB_ID = "tabId"
HEADER_ORDINAL = "ordinal"
HEADER_TOTAL = "total"
HEADER_CONTENT = "content"
HEADER_ERROR = "error"
