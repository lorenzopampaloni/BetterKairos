"""Calcoli sugli orari, in minuti dalla mezzanotte."""


def to_minutes(hhmm: str) -> int:
    """'08:30' o '08:30:00' -> 510."""
    hours, minutes = hhmm.split(":")[:2]
    return int(hours) * 60 + int(minutes)


def to_hhmm(minutes: int) -> str:
    """510 -> '08:30'."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def free_windows(
    busy: list[tuple[int, int]], open_min: int, close_min: int, min_len: int
) -> list[tuple[int, int]]:
    """Finestre libere tra open_min e close_min, escluse quelle più corte di min_len."""
    free = []
    cursor = open_min
    for start, end in sorted(busy):
        start, end = max(start, open_min), min(end, close_min)
        if end <= start:
            continue
        if start > cursor:
            free.append((cursor, start))
        cursor = max(cursor, end)
    if close_min > cursor:
        free.append((cursor, close_min))
    return [(s, e) for s, e in free if e - s >= min_len]
