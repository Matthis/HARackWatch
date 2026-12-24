"""Virtual machines and apps of a server or NAS, or devices on a shelf, entered as "name" or "name = host"."""


def parse_guests(lines: list[str]) -> list[dict[str, str]]:
    """Return name and host per guest. Raise ValueError on bad or duplicate names."""
    guests: list[dict[str, str]] = []
    for line in lines:
        if not line.strip():
            continue
        name, _, host = (part.strip() for part in line.partition("="))
        if not name or any(g["name"] == name for g in guests):
            raise ValueError(line)
        guests.append({"name": name, "host": host or name})
    return guests
