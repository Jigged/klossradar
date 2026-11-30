"""Postar dagens bästa LEGO-fynd till Discord via en webhook.

Körs efter build.py. Postar bara satser som är nya på listan eller har blivit billigare
sedan förra posten, så att kanalen inte fylls med samma fynd varje dag.

Kör lokalt utan att posta:  python post_discord.py --dry-run
"""
import argparse
import json
import os
import urllib.request

SITE = "https://klossradar.se/sok.html#fynd"
COLOR = 0xC4281C  # Tegelrött, samma som sajten


def kr(n):
    return f"{round(n):,}".replace(",", " ") + " kr"


def pick(deals, posted, min_discount, limit):
    """Väljer de bästa fynden som inte redan postats till samma eller lägre pris."""
    out = []
    for d in deals:
        if (d.get("discount_pct") or 0) < min_discount:
            continue
        prev = posted.get(d["set_no"])
        if prev is not None and d["best_price"] >= prev:
            continue
        out.append(d)
        if len(out) >= limit:
            break
    return out


def embed(d):
    lines = [f"**{kr(d['best_price'])}** hos {d['best_shop']}"]
    if d.get("rrp"):
        lines[0] += f"  ~~{kr(d['rrp'])}~~  **−{d['discount_pct']} %**"
    if d.get("price_per_piece"):
        ppb = d["price_per_piece"]
        lines.append(f"{d['pieces']:,} bitar · {ppb * 100:.0f} öre/bit".replace(",", " ") if ppb < 1 else f"{d['pieces']:,} bitar · {ppb:.2f} kr/bit".replace(",", " ").replace(".", ","))
    lines.append(f"[Alla priser och prishistorik](https://klossradar.se/set/{d['set_no']}.html)")
    e = {"title": f"{d['set_no']} {d['name']}"[:256], "description": "\n".join(lines), "color": COLOR}
    if str(d.get("best_url", "")).startswith("https://"):
        e["url"] = d["best_url"]
    if str(d.get("image") or "").startswith("https://"):
        e["thumbnail"] = {"url": d["image"]}
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deals", default="site/data/deals.json")
    ap.add_argument("--state", default="data/discord_posted.json")
    ap.add_argument("--min-discount", type=int, default=20)
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not os.path.exists(a.deals):
        print("Ingen deals.json än, inget att posta.")
        return
    with open(a.deals, encoding="utf-8") as f:
        deals = json.load(f).get("deals", [])
    posted = {}
    if os.path.exists(a.state):
        with open(a.state, encoding="utf-8") as f:
            posted = json.load(f)

    chosen = pick(deals, posted, a.min_discount, a.limit)
    if not chosen:
        print("Inga nya fynd att posta i dag.")
        return

    payload = {
        "username": "Klossradar",
        "content": f"Dagens LEGO-fynd: {len(chosen)} nya eller billigare satser. Alla fynd: {SITE}\n-# Annonslänkar, Klossradar kan få provision.",
        "embeds": [embed(d) for d in chosen],
        "allowed_mentions": {"parse": []},
    }

    if a.dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return

    url = os.environ.get("DISCORD_WEBHOOK", "")
    if not url:
        print("DISCORD_WEBHOOK saknas, hoppar över Discord.")
        return
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "User-Agent": "Klossradar/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print(f"Postade {len(chosen)} fynd till Discord (status {r.status}).")

    for d in chosen:
        posted[d["set_no"]] = d["best_price"]
    os.makedirs(os.path.dirname(a.state), exist_ok=True)
    with open(a.state, "w", encoding="utf-8") as f:
        json.dump(posted, f, ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
