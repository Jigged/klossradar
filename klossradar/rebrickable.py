"""Hämtar namn, antal bitar, tema och bild per sats från Rebrickables API, med cache så att vi inte frågar i onödan."""
import json
import os
import time
import urllib.error
import urllib.request

BASE = "https://rebrickable.com/api/v3/lego/"


def load_cache(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(path, cache):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=1, sort_keys=True)


def _get(path, key):
    """GET mot Rebrickable. Returnerar JSON, None vid 404, och kastar vid andra fel."""
    req = urllib.request.Request(BASE + path, headers={"Authorization": f"key {key}", "User-Agent": "Klossradar/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    finally:
        time.sleep(1.1)  # Rebrickable tillåter ungefär ett anrop per sekund


def theme_name(theme_id, key, cache):
    """Returnerar huvudtemats namn, t.ex. 'Star Wars' även för undertemat 'Ultimate Collector Series'."""
    themes = cache.setdefault("_themes", {})
    tid = str(theme_id)
    seen = set()
    while tid and tid not in seen:
        seen.add(tid)
        if tid not in themes:
            d = _get(f"themes/{tid}/", key)
            themes[tid] = {"name": d.get("name"), "parent": d.get("parent_id")} if d else {"name": None, "parent": None}
        t = themes[tid]
        if not t["parent"]:
            return t["name"]
        tid = str(t["parent"])
    return None


def lookup(set_no, key, cache):
    """Returnerar {'name', 'pieces', 'year', 'image', 'theme'} eller None om satsen inte finns."""
    cached = cache.get(set_no, "saknas")
    if cached is None or (isinstance(cached, dict) and "theme" in cached):
        return cached
    if not key:
        return cached if isinstance(cached, dict) else None
    try:
        d = _get(f"sets/{set_no}-1/", key)
        if d is None:
            info = None  # Finns inte, cacha det så vi inte frågar igen
        else:
            info = {"name": d.get("name"), "pieces": d.get("num_parts"), "year": d.get("year"),
                    "image": d.get("set_img_url"), "theme": theme_name(d.get("theme_id"), key, cache) if d.get("theme_id") else None}
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"  Rebrickable gick inte att nå för {set_no}: {e}")
        return cached if isinstance(cached, dict) else None
    cache[set_no] = info
    return info
