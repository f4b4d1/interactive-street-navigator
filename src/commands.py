"""
COMMAND MODULE (phases 3 and 4)
===============================
Drives a sequence of instructions the way a passenger would give them.
The commands themselves are German:

    "links, rechts, 2x geradeaus, wenden"  (left, right, 2x straight, turn around)

RULES:
- The car follows bends and places without a real choice on its own.
- "links" (left) means: the next opportunity to turn left.
- "geradeaus" (straight) means: go straight across the next real junction.
- Dead ends are left out: a turn that leads into one does not count.
  Only if the car already is in a dead end does it turn around.
- On request the sequence repeats until a certain distance is reached.
"""

import math
import re
from dataclasses import dataclass

from navigator import best_exit, find_dead_ends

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
MAX_LOOP_KM = 30
MAX_LOOP_COMMANDS = 2000        # "turn around" on a 5 m street would otherwise never end


class CommandError(ValueError):
    """The input cannot be understood."""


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
        # Check before multiplying, so that "999999999x links" does not fill up the memory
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


@dataclass
class CommandRun:
    done: int = 0             # commands executed
    skipped: int = 0          # turns not taken because they lead into a dead end
    message: str | None = None   # None if everything worked


def run_commands(navigator, commands, loop_meters=None):
    """
    Executes commands. Afterwards navigator.path holds the edges driven.

    PARAMETERS:
        loop_meters: None = execute the commands once.
                     Otherwise they are repeated until this distance is reached.
                     The car then keeps driving if a command is not possible, and
                     tries it again at the next junction.
    """
    dead_ends = find_dead_ends(navigator.graph)
    if len(dead_ends) == navigator.graph.number_of_edges():
        dead_ends = set()          # a village without a single circuit: nothing else to drive on

    run = CommandRun()
    looping = loop_meters is not None
    limit = navigator.total_distance + loop_meters if looping else math.inf
    while navigator.total_distance < limit and (looping or run.done < len(commands)):
        if looping and run.done >= MAX_LOOP_COMMANDS:
            run.message = f"Nach {MAX_LOOP_COMMANDS} Kommandos ist Schluss."
            break
        command = commands[run.done % len(commands)]
        if _run_single(navigator, command, dead_ends, limit, run):
            run.done += 1
        elif navigator.total_distance < limit:
            run.message = (f"Kommando {run.done + 1} („{GERMAN[command]}“) war nicht möglich. "
                           "Das Auto hält davor an.")
            break
    return run


def _run_single(navigator, command, dead_ends, limit, run):
    looping = math.isfinite(limit)
    for _ in range(MAX_EDGES_PER_COMMAND):
        if navigator.total_distance >= limit:
            return False
        exits = navigator.get_exits()
        back = best_exit(exits, "back")
        if command == "back" and back:
            navigator.drive(back.edge)
            return True
        if command == "back" and not looping:        # one-way street
            return False

        options = [e for e in exits if e.direction != "back"]
        usable = [e for e in options if e.edge not in dead_ends]
        if not usable:                               # already inside a dead end -> turn around
            if not back:
                return False
            navigator.drive(back.edge)
            continue

        if len(options) == 1:                        # no real choice
            navigator.drive(options[0].edge)
            if command == options[0].direction and command != "straight":
                return True
            continue

        chosen = best_exit(usable, command)
        if chosen:
            navigator.drive(chosen.edge)
            return True
        if best_exit(options, command):
            run.skipped += 1

        # Not possible here: drive on and try again at the next junction
        onwards = best_exit(usable, "straight")
        if not onwards and (looping or len(usable) == 1):
            onwards = min(usable, key=lambda e: abs(e.angle))
        if not onwards:                              # e.g. a T-junction without "straight"
            return False
        navigator.drive(onwards.edge)
    return False
