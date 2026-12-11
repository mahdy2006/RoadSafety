"""Minimal NMEA 0183 parser for GGA (position/fix) and RMC (speed) sentences."""


def verify_checksum(sentence):
    if not sentence.startswith("$") or "*" not in sentence:
        return False
    body, _, given = sentence[1:].partition("*")
    calc = 0
    for ch in body:
        calc ^= ord(ch)
    try:
        return calc == int(given.strip()[:2], 16)
    except ValueError:
        return False


def _degrees(value, hemisphere):
    """Convert NMEA (d)ddmm.mmmm to signed decimal degrees."""
    if not value or not hemisphere:
        return None
    try:
        dot = value.index(".")
        deg = float(value[:dot - 2])
        minutes = float(value[dot - 2:])
    except ValueError:
        return None
    result = deg + minutes / 60.0
    return -result if hemisphere in ("S", "W") else result


def parse_nmea(sentence):
    """Return a dict for a valid GGA/RMC sentence, else None."""
    sentence = sentence.strip()
    if not verify_checksum(sentence):
        return None
    fields = sentence[1:sentence.index("*")].split(",")
    kind = fields[0][-3:]
    try:
        if kind == "GGA" and len(fields) >= 8:
            quality = int(fields[6] or 0)
            return {"type": "GGA", "lat": _degrees(fields[2], fields[3]), "lon": _degrees(fields[4], fields[5]),
                    "fix_quality": quality, "satellites": int(fields[7] or 0)}
        if kind == "RMC" and len(fields) >= 8:
            speed = float(fields[7]) * 1.852 if fields[7] else None   # knots -> km/h
            return {"type": "RMC", "valid": fields[2] == "A", "lat": _degrees(fields[3], fields[4]),
                    "lon": _degrees(fields[5], fields[6]), "speed_kmh": speed}
    except ValueError:
        return None
    return None
