"""Small, bounded conversation memory per player: last few turns, sanitized, no logs or secrets."""
from __future__ import annotations

import re
from collections import deque

MAX_TURNS = 4
MAX_TEXT = 160
_REDACT = (
    (re.compile(r"https?://\S+", re.IGNORECASE), "[link]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), "[email]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[address]"),
)


class Verlauf:
    def __init__(self, max_turns: int = MAX_TURNS, max_text: int = MAX_TEXT) -> None:
        self.max_turns, self.max_text = max_turns, max_text
        self._pro: dict[str, deque[dict]] = {}

    def _sauber(self, text) -> str:
        if not isinstance(text, str):
            return ""
        text = re.sub(r"[\x00-\x1f\x7f]+", " ", text)
        for muster, ersatz in _REDACT:
            text = muster.sub(ersatz, text)
        return " ".join(text.split())[:self.max_text].strip()

    def add(self, von: str, rolle: str, text: str) -> None:
        if not von or rolle not in ("user", "bot"):
            return
        sauber = self._sauber(text)
        if not sauber or (rolle == "bot" and sauber.startswith("Agent:")):
            return
        turns = self._pro.setdefault(von, deque(maxlen=self.max_turns))
        if turns and turns[-1] == {"role": rolle, "text": sauber}:
            return
        turns.append({"role": rolle, "text": sauber})

    def fuer(self, von: str) -> list[dict]:
        return [dict(turn) for turn in self._pro.get(von, ())]

    def loeschen(self, von: str | None = None) -> None:
        if von is None:
            self._pro.clear()
        else:
            self._pro.pop(von, None)
