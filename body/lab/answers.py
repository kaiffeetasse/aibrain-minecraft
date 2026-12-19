"""B21.3: Tag/Nacht und Online-Liste werden aus dem echten Zustand beantwortet."""
from __future__ import annotations

import time

from talk import ask, prepare


def day_night(lab) -> dict:
    kai = prepare(lab)
    lab.rc("time set midnight")
    time.sleep(1)
    night = ask(kai, "is it day or night?", "It is night")
    lab.rc("time set 6000")
    time.sleep(1)
    day = ask(kai, "ist es tag oder nacht?", "It is day")
    return {"ok": night is not None and day is not None, "night": night, "day": day}


def online(lab) -> dict:
    kai = prepare(lab)
    english = ask(kai, "who is online?", "Kai")
    german = ask(kai, "wer ist online?", "Kai")
    return {"ok": english is not None and german is not None, "english": english, "german": german}


SCENES = {"Tag und Nacht": day_night, "Wer ist online": online}
