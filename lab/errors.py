"""Tell provider/infrastructure failures apart from agent failures.

Infra failures (rate limits, quota, bad key, network, provider 5xx) say nothing about the
agent. If they were recorded as crashes they would inflate crash and false-alarm rates and
make results depend on which key you happened to use. So they are retried or stop the batch,
and are never written to the results file.
"""
from __future__ import annotations

import re

_PATTERNS = [
    # order matters: first match wins
    ("auth", r"\b401\b|\b403\b|unauthori[sz]ed|authentication|invalid[ _-]?api[ _-]?key|"
             r"api key not valid|permission ?denied|incorrect api key"),
    # per-minute limits often also say "quota" and "billing" (Gemini does): check them first
    ("rate_limit", r"per ?minute|perminute|please retry in|retry_delay|retry after"),
    ("quota", r"insufficient_quota|exceeded your current quota|billing|per ?day|perday|daily|"
              r"credits? (are )?exhausted|out of credits|free[- ]tier limit"),
    ("rate_limit", r"\b429\b|rate[ _-]?limit|resource[ _-]?exhausted|too many requests|"
                   r"tokens per minute|requests per minute|quota"),
    ("server", r"\b5\d\d\b|internal ?server ?error|service ?unavailable|overloaded|bad gateway|"
               r"gateway time-?out|upstream"),
    ("network", r"timed? ?out|timeout|connection (error|reset|refused|aborted)|apiconnectionerror|"
                r"connecterror|actively refused|no connection could be made|winerror 10061|"
                r"name resolution|temporarily unavailable|remote ?protocol|\bssl\b"),
]
_COMPILED = [(kind, re.compile(p, re.I)) for kind, p in _PATTERNS]

RETRYABLE = {"rate_limit", "server", "network"}
FATAL = {"auth", "quota"}


def classify(exc: BaseException) -> str | None:
    """Return 'auth' | 'quota' | 'rate_limit' | 'server' | 'network', or None for agent errors."""
    seen = set()
    e: BaseException | None = exc
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        text = f"{type(e).__name__} {e} {getattr(e, 'status_code', '')}"
        for kind, rx in _COMPILED:
            if rx.search(text):
                return kind
        e = e.__cause__ or e.__context__
    return None


def classify_text(message: str | None) -> str | None:
    """classify() for an error already stored as text (e.g. a results row)."""
    if not message:
        return None
    for kind, rx in _COMPILED:
        if rx.search(message):
            return kind
    return None


class StopBatch(RuntimeError):
    """The key can't continue (bad key, quota used up, or rate limit never clears)."""

    def __init__(self, kind: str, detail: str):
        self.kind = kind
        super().__init__(f"{kind}: {detail}")
