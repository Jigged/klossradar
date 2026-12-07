"""Läser produktflöden (CSV eller XML) från affiliatenätverken och plockar ut LEGO-satser."""
import csv
import gzip
import io
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

# Setnummer är oftast 4–6 siffror. Vi hoppar över tal som följs av "bitar", "delar" eller "pcs".
SET_NO = re.compile(r"(?<![\d.,])(\d{4,6})(?![\d.,]|\s*(?:bitar|delar|pcs|pieces|st\b))", re.I)


def unpack(raw):
    """Packar upp gzip- eller zip-komprimerade flöden, vilket Awin och andra nätverk ofta skickar."""
    if raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw)
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            name = next(n for n in z.namelist() if not n.endswith("/"))
            return z.read(name)
    return raw


def read_source(feed):
    """Hämtar flödet från en lokal fil eller från en URL i en miljövariabel."""
    if feed.get("file"):
        with open(feed["file"], "rb") as f:
            return unpack(f.read())
    url = os.environ.get(feed.get("url_env", ""), "")
    if not url:
        print(f"  Hoppar över {feed['shop']}: miljövariabeln {feed.get('url_env')} saknas")
        return None
    req = urllib.request.Request(url, headers={"User-Agent": "Klossradar/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return unpack(r.read())


def parse_price(value):
    """'1 299,00 SEK' -> 1299.0. Returnerar None om det inte går."""
    if value is None:
        return None
    s = re.sub(r"[^\d,.\-]", "", str(value))
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        p = float(s)
        return p if p > 0 else None
    except ValueError:
        return None


def find_set_no(*texts):
    for t in texts:
        if not t:
            continue
        hits = SET_NO.findall(str(t))
        five = [h for h in hits if len(h) == 5]
        if five or hits:
            return (five or hits)[0]
    return None


def rows_from_csv(raw):
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:5000], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return list(csv.DictReader(io.StringIO(text), dialect=dialect))


def rows_from_xml(raw, item_tag):
    root = ET.fromstring(raw)
    rows = []
    for el in root.iter():
        if el.tag.split("}")[-1] == item_tag:
            rows.append({c.tag.split("}")[-1]: (c.text or "").strip() for c in el})
    return rows


def in_stock(value):
    if value is None or value == "":
        return True
    v = str(value).strip().lower()
    return v not in {"0", "false", "no", "nej", "out of stock", "out_of_stock", "slut", "ej i lager"}


def load_feed(feed):
    raw = read_source(feed)
    if raw is None:
        return []
    fmt = feed.get("format", "csv")
    rows = rows_from_xml(raw, feed.get("item_tag", "product")) if fmt == "xml" else rows_from_csv(raw)
    f = feed["fields"]
    if rows:
        # Kolumnnamn är inte hemliga; de behövs för att mappa nya flöden rätt.
        print(f"  {feed['shop']}: kolumner = {sorted(rows[0].keys())}")
        missing = [v for k, v in f.items() if v and v not in rows[0]]
        if missing:
            print(f"  {feed['shop']}: VARNING, saknade kolumner i config: {missing}")
    offers = []
    for r in rows:
        title = r.get(f["title"], "")
        brand = r.get(f.get("brand", ""), "") or ""
        if "lego" not in (brand + " " + title).lower():
            continue
        price = parse_price(r.get(f["price"]))
        set_no = find_set_no(r.get(f.get("set_no", ""), ""), title)
        if not price or not set_no:
            continue
        offers.append({
            "shop": feed["shop"],
            "set_no": set_no,
            "title": title.strip(),
            "price": round(price, 2),
            "regular_price": parse_price(r.get(f.get("regular_price", ""))),
            "url": r.get(f["url"], ""),
            "image": r.get(f.get("image", ""), ""),
            "in_stock": in_stock(r.get(f.get("in_stock", ""))),
            "is_rrp_source": bool(feed.get("is_rrp_source")),
        })
    print(f"  {feed['shop']}: {len(rows)} produkter, {len(offers)} LEGO-satser")
    if rows and not offers:
        lego = [r for r in rows if "lego" in " ".join(str(v) for v in r.values()).lower()]
        print(f"  {feed['shop']}: {len(lego)} rader nämner LEGO någonstans. Exempel:")
        for r in lego[:8]:
            print("    ", {k: str(r.get(k, ""))[:80] for k in ("title", "brand", "model", "sku", "price", "currency", "category")})
    return offers
