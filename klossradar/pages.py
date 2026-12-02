"""Skapar en statisk sida per set och en sitemap. Allt skrivs som färdig HTML så att Google kan läsa det."""
import datetime as dt
import glob
import html
import os
import re

NB = " "
STATIC_PAGES = ["", "sok.html", "julklappar.html", "pris-per-bit.html"]


def esc(v):
    return html.escape(str(v if v is not None else ""), quote=True)


def kr(v):
    return f"{round(v):,}".replace(",", NB) + NB + "kr"


def per_piece(v):
    return (f"{v:.2f}".replace(".", ",") + NB + "kr") if v >= 1 else f"{round(v * 100)}{NB}öre"


def slug(text):
    s = str(text or "").lower()
    for a, b in (("å", "a"), ("ä", "a"), ("ö", "o"), ("é", "e"), ("ü", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def safe_url(u):
    return esc(u) if str(u or "").startswith("https://") else ""


def daily_lows(history, set_no, days, today):
    """Lägsta pris per dag bland alla butiker, de senaste `days` dagarna."""
    start = (today - dt.timedelta(days=days)).isoformat()
    lows = {}
    for date, sno, _shop, price in history:
        if sno == set_no and date >= start:
            lows[date] = min(lows.get(date, price), price)
    return sorted(lows.items())


def chart_svg(points, rrp):
    """Enkelt linjediagram över lägsta dagspris. Etiketter ligger i HTML bredvid, inte i SVG:n."""
    W, H, P = 600, 160, 8
    vals = [p for _, p in points] + ([rrp] if rrp else [])
    lo, hi = min(vals) * 0.95, max(vals) * 1.03
    x = lambda i: P + i * (W - 2 * P) / max(1, len(points) - 1)
    y = lambda v: H - P - (v - lo) / (hi - lo or 1) * (H - 2 * P)
    path = f"M{x(0):.1f} {y(points[0][1]):.1f}" + "".join(f" H{x(i):.1f} V{y(v):.1f}" for i, (_, v) in enumerate(points) if i)
    area = path + f" H{x(len(points) - 1):.1f} V{H - P} H{x(0):.1f} Z"
    rrp_line = f'<line x1="{P}" x2="{W - P}" y1="{y(rrp):.1f}" y2="{y(rrp):.1f}" class="rrp"/>' if rrp else ""
    return (f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" class="hist" aria-hidden="true">'
            f'<path d="{area}" class="area"/>{rrp_line}<path d="{path}" class="line"/></svg>')


THEME_PAGES = set()  # Slugs för teman som har en egen sida, fylls i av write_theme_pages


def theme_href(theme):
    t = slug(theme)
    return f"/tema/{t}.html" if t in THEME_PAGES else f"/sok.html#{t}"


def set_body(d, offers, history, today):
    """HTML för en sets sida. `offers` innehåller även butiker där satsen är slut."""
    theme = d.get("theme")
    in_stock = [o for o in offers if o["in_stock"]]
    best = d.get("best_price")
    lows90 = daily_lows(history, d["set_no"], 90, today)
    low90 = min([p for _, p in lows90] + ([best] if best else []), default=None)
    img = safe_url(d.get("image"))

    facts = []
    if theme:
        facts.append(f'<a href="{theme_href(theme)}">{esc(theme)}</a>')
    if d.get("pieces"):
        facts.append(f"{d['pieces']:,}".replace(",", NB) + " bitar")
    if d.get("year"):
        facts.append(esc(d["year"]))

    stats = []
    if best:
        stats.append(("Bästa pris nu", kr(best)))
    if d.get("rrp"):
        stats.append(("Ordinarie pris", kr(d["rrp"])))
    if d.get("discount_pct"):
        stats.append(("Rabatt", f"−{d['discount_pct']}{NB}%"))
    if d.get("price_per_piece"):
        stats.append(("Pris per bit", per_piece(d["price_per_piece"])))
    if low90:
        stats.append(("Lägsta 90 dagar", kr(low90)))

    rows = "".join(
        f'<tr><td>{esc(o["shop"])}</td><td class="n">{kr(o["price"])}</td>'
        f'<td>{"I lager" if o["in_stock"] else "Slut"}</td>'
        f'<td class="n">{f"""<a class="buy" href="{safe_url(o["url"])}" rel="sponsored nofollow noopener" target="_blank">Till butiken</a>""" if o["in_stock"] and safe_url(o["url"]) else ""}</td></tr>'
        for o in sorted(offers, key=lambda o: (not o["in_stock"], o["price"])))

    if len(lows90) >= 2:
        hist = (f'<div class="histbox">{chart_svg(lows90, d.get("rrp"))}</div>'
                f'<p class="meta">Lägsta pris per dag bland alla butiker, {esc(lows90[0][0])} till {esc(lows90[-1][0])}.'
                f'{" Streckad linje: ordinarie pris." if d.get("rrp") else ""} Högst {kr(max(p for _, p in lows90))}, lägst {kr(low90)}.</p>')
    else:
        hist = '<p class="meta">Prishistoriken byggs upp natt för natt. Kom tillbaka om några dagar.</p>'

    status = (f"Finns i lager hos {len(in_stock)} {'butik' if len(in_stock) == 1 else 'butiker'}."
              if in_stock else "Slut i lager hos alla butiker vi bevakar just nu.")

    return f"""
<header class="band shead">
  <div class="wrap sgrid">
    <div class="spic">{f'<img src="{img}" alt="{esc(d["name"])}" referrerpolicy="no-referrer">' if img else ''}</div>
    <div>
      <p class="crumb"><a href="/sok.html">Sök set</a>{f' › <a href="{theme_href(theme)}">{esc(theme)}</a>' if theme else ''}</p>
      <h1>{esc(d["set_no"])} {esc(d["name"])}</h1>
      <p class="facts">{" · ".join(facts)}</p>
      <p class="status">{status}</p>
      <dl class="stats">{"".join(f"<div><dt>{esc(a)}</dt><dd>{b}</dd></div>" for a, b in stats)}</dl>
    </div>
  </div>
</header>
<main>
<section class="band">
  <div class="wrap split">
    <div>
      <h2>Priser i butikerna</h2>
      <div class="scroll"><table><thead><tr><th>Butik</th><th class="n">Pris</th><th>Lager</th><th class="n"></th></tr></thead><tbody>{rows}</tbody></table></div>
      <p class="meta">Priserna uppdateras varje natt och kan ha ändrats sedan dess.</p>
    </div>
    <div>
      <h2>Prishistorik</h2>
      {hist}
    </div>
  </div>
</section>
</main>"""


def write_set_pages(deals_by_no, offers_by_no, history, template, out_dir, site_url, today=None):
    """Skriver set/<nr>.html för alla set i flödena och tar bort sidor för set som försvunnit helt."""
    os.makedirs(out_dir, exist_ok=True)
    today = dt.date.fromisoformat(today) if today else dt.date.today()
    written = set()
    for set_no, d in deals_by_no.items():
        name = f"{set_no} {d['name']}"
        desc = (f"Jämför priset på LEGO {name} i svenska butiker. "
                + (f"Just nu från {kr(d['best_price'])}" + (f", {d['discount_pct']} % under ordinarie pris" if d.get("discount_pct") else "") + "." if d.get("best_price") else "Se pris och lagerstatus.")
                + " Med pris per bit och prishistorik.")
        url = f"{site_url}/set/{set_no}.html"
        page = (template.replace("{{TITLE}}", esc(f"LEGO {name} – pris och prishistorik | Klossradar"))
                .replace("{{DESC}}", esc(desc)).replace("{{URL}}", esc(url))
                .replace("{{BODY}}", set_body(d, offers_by_no[set_no], history, today)))
        with open(os.path.join(out_dir, f"{set_no}.html"), "w", encoding="utf-8") as f:
            f.write(page)
        written.add(f"{set_no}.html")
    for old in glob.glob(os.path.join(out_dir, "*.html")):
        if os.path.basename(old) not in written:
            os.remove(old)
    return sorted(written)


MIN_SETS_PER_THEME = 3  # Färre set än så blir en tunn sida, då hänvisar vi till sökningen i stället


def theme_rows(items):
    return "".join(
        f'<tr><td><a href="/set/{esc(d["set_no"])}.html">{esc(d["set_no"])} {esc(d["name"])}</a></td>'
        f'<td class="n">{kr(d["best_price"])}</td>'
        f'<td class="n">{f"−{d['discount_pct']}{NB}%" if d.get("discount_pct") else "–"}</td>'
        f'<td class="n">{per_piece(d["price_per_piece"]) if d.get("price_per_piece") else "–"}</td>'
        f'<td>{esc(d["best_shop"])}</td></tr>'
        for d in items)


def theme_body(theme, items):
    n = len(items)
    by_off = sorted(items, key=lambda d: (-(d.get("discount_pct") or 0), d["best_price"]))
    with_ppb = [d for d in items if d.get("price_per_piece")]
    best_off = by_off[0] if by_off and by_off[0].get("discount_pct") else None
    best_ppb = min(with_ppb, key=lambda d: d["price_per_piece"]) if with_ppb else None
    cheapest = min(items, key=lambda d: d["best_price"])
    lead = f"{n} LEGO {esc(theme)}-set finns i lager hos butikerna vi bevakar just nu."
    if best_off:
        lead += f" Störst rabatt har {esc(best_off['set_no'])} {esc(best_off['name'])}, {best_off['discount_pct']}{NB}% under ordinarie pris."
    if best_ppb:
        lead += f" Mest bitar för pengarna ger {esc(best_ppb['set_no'])} {esc(best_ppb['name'])} med {per_piece(best_ppb['price_per_piece'])} per bit."
    stats = [("Set i lager", str(n)), ("Billigaste set", kr(cheapest["best_price"]))]
    if best_off:
        stats.append(("Största rabatt", f"−{best_off['discount_pct']}{NB}%"))
    if best_ppb:
        stats.append(("Lägst per bit", per_piece(best_ppb["price_per_piece"])))
    head = '<thead><tr><th>Set</th><th class="n">Bästa pris</th><th class="n">Rabatt</th><th class="n">Per bit</th><th>Butik</th></tr></thead>'
    top = [d for d in by_off if d.get("discount_pct")][:10]
    top_html = (f'<h2>Störst rabatt just nu</h2><div class="scroll"><table>{head}<tbody>{theme_rows(top)}</tbody></table></div>'
                if top else "")
    ppb_html = (f'<h2>Mest bitar för pengarna</h2><div class="scroll"><table>{head}<tbody>{theme_rows(sorted(with_ppb, key=lambda d: d["price_per_piece"])[:10])}</tbody></table></div>'
                if len(with_ppb) >= 3 else "")
    all_html = f'<h2>Alla {esc(theme)}-set i lager</h2><div class="scroll"><table>{head}<tbody>{theme_rows(sorted(items, key=lambda d: d["set_no"]))}</tbody></table></div>'
    return f"""
<header class="band shead">
  <div class="wrap">
    <p class="crumb"><a href="/sok.html">Sök set</a> › <a href="/tema/">Teman</a></p>
    <h1>LEGO {esc(theme)}: priser och bästa köp</h1>
    <p class="status" style="max-width:46em">{lead}</p>
    <dl class="stats">{"".join(f"<div><dt>{esc(a)}</dt><dd>{b}</dd></div>" for a, b in stats)}</dl>
  </div>
</header>
<main>
<section class="band"><div class="wrap">
{top_html}
{ppb_html}
{all_html}
<p class="meta">Priserna uppdateras varje natt. Klicka på ett set för alla butikers priser och prishistorik, eller <a href="/sok.html#{slug(theme)}">filtrera {esc(theme)} i sökningen</a>.</p>
</div></section>
</main>"""


def write_theme_pages(deals, template, out_dir, site_url):
    """Skriver tema/<slug>.html för teman med minst MIN_SETS_PER_THEME set i lager, plus tema/index.html."""
    os.makedirs(out_dir, exist_ok=True)
    groups = {}
    for d in deals:
        if d.get("theme"):
            groups.setdefault(d["theme"], []).append(d)
    keep = {t: items for t, items in groups.items() if len(items) >= MIN_SETS_PER_THEME and slug(t)}
    THEME_PAGES.clear()
    THEME_PAGES.update(slug(t) for t in keep)
    written = []
    for theme, items in keep.items():
        name = f"LEGO {theme}: priser och bästa köp | Klossradar"
        desc = f"Jämför priser på {len(items)} LEGO {theme}-set i svenska butiker. Störst rabatt, mest bitar för pengarna och alla set i lager, uppdaterat varje natt."
        url = f"{site_url}/tema/{slug(theme)}.html"
        page = (template.replace("{{TITLE}}", esc(name)).replace("{{DESC}}", esc(desc))
                .replace("{{URL}}", esc(url)).replace("{{BODY}}", theme_body(theme, items)))
        with open(os.path.join(out_dir, f"{slug(theme)}.html"), "w", encoding="utf-8") as f:
            f.write(page)
        written.append(f"{slug(theme)}.html")
    cards = "".join(f'<a class="tcard" href="/tema/{slug(t)}.html"><b>{esc(t)}</b><span>{len(items)} set i lager</span></a>'
                    for t, items in sorted(keep.items(), key=lambda kv: (-len(kv[1]), kv[0])))
    body = f"""
<header class="band shead"><div class="wrap">
  <p class="crumb"><a href="/sok.html">Sök set</a></p>
  <h1>LEGO-teman</h1>
  <p class="status">Priser och bästa köp per tema. Bara teman med minst {MIN_SETS_PER_THEME} set i lager har en egen sida.</p>
</div></header>
<main><section class="band"><div class="wrap">
<div class="tgrid">{cards or '<p class="meta">Temasidorna skapas automatiskt när de första butikernas priser är inkopplade.</p>'}</div>
</div></section></main>"""
    page = (template.replace("{{TITLE}}", "LEGO-teman: priser per tema | Klossradar")
            .replace("{{DESC}}", "Alla LEGO-teman med set i lager i svenska butiker: Star Wars, Technic, Icons och fler, med rabatter och pris per bit.")
            .replace("{{URL}}", f"{site_url}/tema/").replace("{{BODY}}", body))
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    for old in glob.glob(os.path.join(out_dir, "*.html")):
        b = os.path.basename(old)
        if b != "index.html" and b not in written:
            os.remove(old)
    return written


def write_sitemap(path, site_url, set_files, today=None, theme_files=()):
    today = today or dt.date.today().isoformat()
    urls = ([f"{site_url}/{p}" for p in STATIC_PAGES] + [f"{site_url}/tema/"] + [f"{site_url}/tema/{f}" for f in theme_files]
            + [f"{site_url}/set/{f}" for f in set_files])
    body = "\n".join(f"  <url><loc>{esc(u)}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n')
