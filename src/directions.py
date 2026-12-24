"""
WEGBESCHREIBUNG
===============
Macht aus einer Liste von Kanten Anweisungen wie:
    "Links abbiegen auf Wuppertaler Straße" (in 350 m)
"""

from geo import normalize_angle
from navigator import arrival_heading, departure_heading, find_exits


def describe_route(graph, path):
    """
    RÜCKGABE: Liste von Schritten
        text      Anweisung
        icon      'start', 'left', 'slight-left', 'right', 'slight-right',
                  'straight', 'back', 'roundabout' oder 'goal'
        at        Meter ab Start, bei denen die Anweisung gilt
        street    Straße nach der Anweisung
    """
    if not path:
        return []

    first = graph.edges[path[0]]
    steps = [_step(f"Losfahren{_on(first)}", "start", 0, first)]
    position = first["length"]
    index = 1
    while index < len(path):
        before, after = path[index - 1], path[index]
        data_before, data_after = graph.edges[before], graph.edges[after]

        if _is_roundabout(data_after) and not _is_roundabout(data_before):
            end = index
            while end < len(path) and _is_roundabout(graph.edges[path[end]]):
                end += 1
            number = _count_exits(graph, path[index:end])
            leaving = graph.edges[path[end]] if end < len(path) else data_after
            steps.append(_step(f"Im Kreisverkehr die {number}. Ausfahrt nehmen{_on(leaving)}",
                               "roundabout", position, leaving))
            position += sum(graph.edges[e]["length"] for e in path[index:min(end + 1, len(path))])
            index = end + 1
            continue

        step = _turn(graph, before, after, data_before, data_after)
        if step:
            steps.append(_step(*step, position, data_after))
        position += data_after["length"]
        index += 1

    steps.append(_step("Ziel erreicht", "goal", position, graph.edges[path[-1]]))
    return steps


def _turn(graph, before, after, data_before, data_after):
    """Anweisung für eine Kreuzung oder None, wenn es einfach weitergeht."""
    if data_before["reverse"] == after:
        return "Wenden", "back"

    exits = find_exits(graph, before[1], arrival_heading(data_before), before)
    choices = [e for e in exits if e.direction != "back"]
    angle = normalize_angle(departure_heading(data_after) - arrival_heading(data_before))
    same_street = data_before["street"] == data_after["street"]

    # Ohne Alternative oder wenn die Straße nur leicht weiterläuft: nichts sagen
    if len(choices) <= 1 or (same_street and abs(angle) < 50):
        return None
    side = "Links" if angle < 0 else "Rechts"
    icon = "left" if angle < 0 else "right"
    if abs(angle) < 20:
        return f"Geradeaus weiter{_on(data_after)}", "straight"
    if abs(angle) < 50:
        return f"{side} halten{_on(data_after)}", f"slight-{icon}"
    if abs(angle) > 130:
        return f"Scharf {side.lower()} abbiegen{_on(data_after)}", icon
    return f"{side} abbiegen{_on(data_after)}", icon


def _step(text, icon, at, data):
    return {"text": text, "icon": icon, "at": round(at, 1), "street": data["street"]}


def _on(data):
    return f" auf {data['street']}" if data["street"] else ""


def _is_roundabout(data):
    return data.get("junction") in ("roundabout", "circular")


def _count_exits(graph, ring):
    """Zählt, an wie vielen Ausfahrten man vorbeikommt (die genommene zählt mit)."""
    count = 0
    for edge in ring:
        if any(not _is_roundabout(d) for *_, d in graph.out_edges(edge[1], data=True)):
            count += 1
    return max(count, 1)
