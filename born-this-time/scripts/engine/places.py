"""Offline place lookup (GeoNames) so the globe stops on the right spot."""
import functools, math, unicodedata

ALIASES = {"usa": "US", "us": "US", "united states of america": "US", "america": "US", "uk": "GB", "britain": "GB", "england": "GB",
           "russia": "RU", "soviet union": None, "ussr": None, "south korea": "KR", "north korea": "KP", "iran": "IR", "vietnam": "VN",
           "czech republic": "CZ", "turkey": "TR", "burma": "MM", "syria": "SY", "laos": "LA"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("-", " ").split())


@functools.lru_cache(maxsize=1)
def database():
    import geonamescache
    gc = geonamescache.GeonamesCache(min_city_population=1000)
    countries = {norm(c["name"]): c["iso"] for c in gc.get_countries().values()}
    return countries, list(gc.get_cities().values())


def country_code(name):
    countries, _ = database()
    return ALIASES[norm(name)] if norm(name) in ALIASES else countries.get(norm(name))


def split(text):
    parts = [p.strip() for p in text.split(",")]
    return parts[0], parts[-1] if len(parts) > 1 else ""


def locate(city, country=""):
    """Matching places, biggest first."""
    countries, cities = database()
    code = country_code(country) if country else None
    if country and not code:
        return []
    key = norm(city)
    pool = [c for c in cities if not code or c["countrycode"] == code]
    hits = [c for c in pool if norm(c["name"]) == key]
    if not hits:
        hits = [c for c in pool if any(norm(a) == key for a in c.get("alternatenames", []) if a.isascii())]
    names = {v: k.title() for k, v in countries.items()}
    return [dict(name=c["name"], country=names.get(c["countrycode"], c["countrycode"]), lat=round(float(c["latitude"]), 4),
                 lon=round(float(c["longitude"]), 4), population=int(c["population"]))
            for c in sorted(hits, key=lambda c: -c["population"])]


def km(a, b, c, d):
    a, b, c, d = map(math.radians, (a, b, c, d))
    return 12742 * math.asin(math.sqrt(math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2))


def check(place):
    """Verify or fill place["lat"/"lon"]. Returns (errors, warnings)."""
    has = place.get("lat") is not None and place.get("lon") is not None
    missing = 'place: "lat" and "lon" are required: this place is not in the offline list, so research its coordinates'
    if place.get("exact"):
        return ([] if has else [missing]), []
    try:
        hits = locate(place["city"], place["country"])
        code = country_code(place["country"])
    except ImportError:
        return ([] if has else [missing]), ["place lookup unavailable (run setup again); coordinates were not verified"]
    if not has:
        if not hits:
            return [missing], []
        place["lat"], place["lon"] = hits[0]["lat"], hits[0]["lon"]
        extra = f" Several places share this name; check it is the right one." if len(hits) > 1 else ""
        return [], [f'place: coordinates filled in: {place["lat"]}, {place["lon"]}.{extra}']
    lat, lon = float(place["lat"]), float(place["lon"])
    if hits:
        best = min(hits, key=lambda h: km(lat, lon, h["lat"], h["lon"]))
        dist = km(lat, lon, best["lat"], best["lon"])
        if dist > 60:
            return [f'place: ({lat}, {lon}) is {dist:.0f} km from {best["name"]}, {place["country"]} ({best["lat"]}, {best["lon"]}). '
                    'Fix the numbers, or add "exact": true if you are sure.'], []
        return [], []
    if code:
        near = min((km(lat, lon, float(c["latitude"]), float(c["longitude"])) for c in database()[1] if c["countrycode"] == code), default=0)
        if near > 600:
            return [f'place: ({lat}, {lon}) is not in {place["country"]}. Check for swapped or wrong-sign numbers ("exact": true to override).'], []
    return [], [f'place: "{place["city"]}" is not in the offline list; check the coordinates against a source']
