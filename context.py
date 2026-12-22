"""Short-term memory that lets follow-up commands make sense (single user)."""
import re
import time

WINDOW_SECONDS = 120
_LEVEL_KEYS = ("volume_change", "brightness_change")
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
             "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


class ConversationContext:
    def __init__(self):
        self.last = None          # (action, time) of the last level or media change
        self.question = None      # ("up" | "down", time) awaiting volume/brightness
        self.files = None         # (paths, time) offered for selection
        self._undo = []

    def _fresh(self, entry):
        return entry is not None and time.time() - entry[1] < WINDOW_SECONDS

    def remember(self, action: dict):
        kept = {k: action[k] for k in (*_LEVEL_KEYS, "media_action") if action.get(k)}
        if kept:
            self.last = (kept, time.time())

    def offer_files(self, paths: list):
        self.files = (list(paths), time.time())

    def push_undo(self, kind: str, previous: str):
        self._undo.append((kind, previous))
        del self._undo[:-5]

    def pop_undo(self):
        return self._undo.pop() if self._undo else None

    def follow_up(self, query: str):
        """Return an action for a context-dependent phrase, or None."""
        q = query.lower().strip().rstrip(".?!")

        if self._fresh(self.files):
            match = re.fullmatch(r"(?:open )?(?:the )?(?:number )?(\d|first|second|third|fourth|fifth|one|two|three|four|five)(?:st|nd|rd|th)?(?: one| file)?", q)
            paths = self.files[0]
            if match:
                word = match.group(1)
                index = int(word) if word.isdigit() else _ORDINALS[word]
                if 1 <= index <= len(paths):
                    self.files = None
                    return {"open_path": paths[index - 1], "response": "Opening it now, sir."}

        if self._fresh(self.question) and q in ("volume", "the volume", "brightness", "the brightness", "screen"):
            sign = "+" if self.question[0] == "up" else "-"
            key = "volume_change" if "volume" in q else "brightness_change"
            self.question = None
            return {key: f"{sign}10%", "response": "Certainly, sir."}

        match = re.fullmatch(r"(?:turn|take) (?:it|that) (up|down)(?: a (?:bit|little))?", q)
        direction = match.group(1) if match else None
        if re.fullmatch(r"(?:a (?:bit|little) )?more", q):
            direction = "up"
        elif re.fullmatch(r"(?:a (?:bit|little) )?less", q):
            direction = "down"

        recent = self.last[0] if self._fresh(self.last) else {}
        if direction:
            for key in _LEVEL_KEYS:
                if key in recent:
                    sign = "+" if direction == "up" else "-"
                    return {key: f"{sign}10%", "response": "Certainly, sir."}
            self.question = (direction, time.time())
            return {"response": "Sir, do you mean the volume or the brightness?"}

        if q in ("again", "do that again", "do it again", "repeat that") and recent:
            return {**recent, "response": "Once more, sir."}
        return None
