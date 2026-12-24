"""
KOMMANDO MODUL (Phase 3 und 4)
==============================
Fährt eine Folge von Anweisungen ab, so wie ein Beifahrer sie geben würde:

    "links, rechts, 2x geradeaus, wenden"

REGELN:
- Kurven und Stellen ohne echte Wahl fährt das Auto von selbst weiter.
- "links" heißt: die nächste Möglichkeit, links abzubiegen.
- "geradeaus" heißt: über die nächste echte Kreuzung geradeaus fahren.
- In einer Sackgasse wird automatisch gewendet.
"""

import re

from navigator import is_dead_end

WORDS = {
    "left": ("links", "link", "l", "left"),
    "right": ("rechts", "r", "right"),
    "straight": ("geradeaus", "gerade", "g", "straight", "s", "weiter"),
    "back": ("wenden", "zurück", "zurueck", "umkehren", "w", "u", "back", "b"),
}
WORD_TO_DIRECTION = {word: name for name, words in WORDS.items() for word in words}
GERMAN = {"left": "links", "right": "rechts", "straight": "geradeaus", "back": "wenden"}

MAX_COMMANDS = 200
MAX_EDGES_PER_COMMAND = 150


class CommandError(ValueError):
    """Die Eingabe ist unverständlich."""


def parse_commands(text):
    """'2x links, rechts' -> ['left', 'left', 'right']"""
    cleaned = re.sub(r"(\d+)\s*(?:x|mal)\b", r"\1 ", text.lower())
    tokens = [t for t in re.split(r"[\s,;.>→]+", cleaned) if t and t not in ("dann", "und", "nach")]

    commands, repeat = [], None
    for token in tokens:
        if token.isdigit():
            repeat = int(token)
            continue
        if token not in WORD_TO_DIRECTION:
            raise CommandError(f"„{token}“ verstehe ich nicht. "
                               "Möglich sind: links, rechts, geradeaus, wenden.")
        # Vor dem Vervielfältigen prüfen, damit "999999999x links" nicht den Speicher füllt
        count = 1 if repeat is None else repeat
        if len(commands) + count > MAX_COMMANDS:
            raise CommandError(f"Höchstens {MAX_COMMANDS} Kommandos auf einmal.")
        commands += [WORD_TO_DIRECTION[token]] * count
        repeat = None
    if repeat is not None:
        raise CommandError(f"Nach „{repeat}“ fehlt eine Richtung.")
    if not commands:
        raise CommandError("Gib mindestens eine Richtung ein, zum Beispiel: links, rechts.")
    return commands


def run_commands(navigator, commands):
    """
    Führt Kommandos aus. Die gefahrenen Kanten stehen danach in navigator.path.

    RÜCKGABE:
        (ausgeführte Kommandos, Meldung) - die Meldung ist None, wenn alles klappt
    """
    for done, command in enumerate(commands):
        if not _run_single(navigator, command):
            return done, (f"Kommando {done + 1} („{GERMAN[command]}“) war nicht möglich. "
                          "Das Auto hält davor an.")
    return len(commands), None


def _run_single(navigator, command):
    if command == "back":
        return navigator.move("back")

    for _ in range(MAX_EDGES_PER_COMMAND):
        exits = navigator.get_exits()
        if is_dead_end(exits):                       # Phase 4: Sackgasse -> wenden
            navigator.drive(exits[0].edge)
            continue

        options = [e for e in exits if e.direction != "back"]
        if len(options) == 1:                        # keine echte Wahl
            chosen = options[0]
            navigator.drive(chosen.edge)
            if command == chosen.direction and command != "straight":
                return True
            continue

        if navigator.move(command):
            return True
        if not navigator.move("straight"):           # z.B. T-Kreuzung ohne "links"
            return False
    return False
