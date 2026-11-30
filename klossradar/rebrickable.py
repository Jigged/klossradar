"""Hämtar antal bitar och namn per sats från Rebrickables API, med cache så att vi inte frågar i onödan."""
import json
import os
import time
import urllib.error
import urllib.request

API = "https://rebrickable.com/api/v3/lego/sets/{}-1/"


def load_cache(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(path, cache):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=1, sort_keys=True)


def lookup(set_no, key, cache):
    """Returnerar {'name', 'pieces', 'year', 'image'} eller None om satsen inte finns."""
    if set_no in cache:
        return cache[set_no]
    if not key:
        return None
    req = urllib.request.Request(API.format(set_no), headers={"Authorization": f"key {key}", "User-Agent": "Klossradar/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
        info = {"name": d.get("name"), "pieces": d.get("num_parts"), "year": d.get("year"), "image": d.get("set_img_url")}
    except urllib.error.HTTPError as e:
        if e.code != 404:
            print(f"  Rebrickable svarade {e.code} för {set_no}")
            return None
        info = None  # Finns inte, cacha det så vi inte frågar igen
    cache[set_no] = info
    time.sleep(1.1)  # Rebrickable tillåter ungefär ett anrop per sekund
    return info
