"""In-memory sessions keyed by session_id. Fine for a demo; a restart clears them."""
import time
import uuid
from dataclasses import dataclass, field

from .agent import AgentState, new_state
from .config import settings


@dataclass
class Session:
    id: str
    state: AgentState
    failures: int = 0                     # consecutive bad-audio attempts
    hi_cache: dict = field(default_factory=dict)   # Hindi translations of free-text fields
    created: float = field(default_factory=time.time)


_sessions: dict = {}


def create() -> Session:
    if len(_sessions) >= settings.max_sessions:          # drop the oldest
        oldest = min(_sessions.values(), key=lambda s: s.created)
        _sessions.pop(oldest.id, None)
    s = Session(id=uuid.uuid4().hex, state=new_state())
    _sessions[s.id] = s
    return s


def get(session_id: str) -> Session:
    return _sessions[session_id]       # raises KeyError if unknown
