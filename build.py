"""Klossradar: kör varje natt. Läser flöden, räknar rabatt och pris per bit, skriver site/data/deals.json.

Kör lokalt:   python build.py
Med exempel:  python build.py --config sample/config.sample.json
"""
import argparse
import csv
import datetime as dt
import json
import os

from klossradar.feeds import load_feed
from klossradar.rebrickable import load_cache, lookup, save_cache
from klossradar.pages import write_set_pages, write_sitemap, write_theme_pages


def build(config_path):
    with open(config_path, encoding="utf-8") as f:
        cfg = json.load(f)
    out_dir = cfg.get("output_dir", "site/data")
    cache_path = cfg.get("cache_file", "data/sets_cache.json")
    history_path = cfg.get("history_file", "data/history.csv")
    key = os.environ.get(cfg.get("rebrickable_key_env", "REBRICKABLE_KEY"), "")

    print("Läser flöden:")
    offers = [o for feed in cfg["feeds"] for o in load_feed(feed)]

    by_set = {}
    for o in offers:
        by_set.setdefault(o["set_no"], []).append(o)

    cache = load_cache(cache_path)
    deals = []
    pages = {}  # Alla set i flödena, även de som är slut, får en egen sida
    for set_no, group in by_set.items():
        info = lookup(set_no, key, cache) or {}
        # Ordinarie pris: LEGO.com:s pris i första hand, annars högsta "ordinarie pris" någon butik anger.
        rrp_src = [o["price"] for o in group if o["is_rrp_source"]] + [o["regular_price"] for o in group if o["is_rrp_source"] and o["regular_price"]]
        rrp = max(rrp_src) if rrp_src else None
        stock = sorted((o for o in group if o["in_stock"]), key=lambda o: o["price"])
        pieces = info.get("pieces") or None
        if not stock:
            pages[set_no] = {"set_no": set_no, "name": info.get("name") or group[0]["title"], "pieces": pieces,
                             "year": info.get("year"), "theme": info.get("theme"), "rrp": rrp,
                             "image": next((o["image"] for o in group if o["image"]), None) or info.get("image"),
                             "best_price": None, "discount_pct": 0, "price_per_piece": None}
            continue
        best = stock[0]
        deals.append({
            "set_no": set_no,
            "name": info.get("name") or best["title"],
            "pieces": pieces,
            "year": info.get("year"),
            "theme": info.get("theme"),
            "image": best["image"] or info.get("image"),
            "rrp": rrp,
            "best_price": best["price"],
            "best_shop": best["shop"],
            "best_url": best["url"],
            "discount_pct": round((1 - best["price"] / rrp) * 100) if rrp and best["price"] < rrp else 0,
            "price_per_piece": round(best["price"] / pieces, 3) if pieces else None,
            "offers": [{"shop": o["shop"], "price": o["price"], "url": o["url"]} for o in stock],
        })
        pages[set_no] = deals[-1]
    save_cache(cache_path, cache)

    deals.sort(key=lambda d: (-d["discount_pct"], d["price_per_piece"] or 99))
    os.makedirs(out_dir, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    with open(os.path.join(out_dir, "deals.json"), "w", encoding="utf-8") as f:
        json.dump({"updated": stamp, "count": len(deals), "deals": deals}, f, ensure_ascii=False, indent=1)

    # Prishistorik, en rad per sats, butik och dag. Körs skriptet flera gånger samma dag sparas bara första priset.
    today = stamp[:10]
    history = []
    if os.path.exists(history_path):
        with open(history_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                try:
                    history.append((r["date"], r["set_no"], r["shop"], float(r["price"])))
                except (KeyError, ValueError):
                    continue
    seen = {(h[0], h[1], h[2]) for h in history}
    new_rows = [(today, o["set_no"], o["shop"], o["price"]) for o in offers
                if o["in_stock"] and (today, o["set_no"], o["shop"]) not in seen]
    os.makedirs(os.path.dirname(history_path), exist_ok=True)
    new_file = not os.path.exists(history_path)
    with open(history_path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "set_no", "shop", "price"])
        w.writerows(new_rows)
    history += new_rows

    # En sida per set och en sitemap som tar med dem
    site_url = cfg.get("site_url", "https://klossradar.se")
    with open(cfg.get("set_template", "templates/set.html"), encoding="utf-8") as f:
        template = f.read()
    theme_files = write_theme_pages(deals, template, cfg.get("theme_dir", "tema"), site_url)  # Först, så setsidorna kan länka hit
    set_files = write_set_pages(pages, by_set, history, template, cfg.get("set_dir", "set"), site_url, today)
    write_sitemap(cfg.get("sitemap_file", "sitemap.xml"), site_url, set_files, today, theme_files)
    print(f"Skrev {len(theme_files)} temasidor.")
    print(f"Skrev {len(set_files)} setsidor och sitemap.")

    print(f"\nKlart: {len(deals)} satser, {sum(1 for d in deals if d['discount_pct'] >= 20)} med minst 20 % rabatt.")
    for d in deals[:5]:
        ppb = f"{d['price_per_piece'] * 100:.0f} öre/bit" if d["price_per_piece"] else "bitar okänt"
        print(f"  {d['set_no']} {d['name']}: {d['best_price']:.0f} kr hos {d['best_shop']}, -{d['discount_pct']} %, {ppb}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    build(ap.parse_args().config)
