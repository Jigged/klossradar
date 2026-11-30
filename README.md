# Klossradar

Svensk LEGO-dealsajt. Skriptet hämtar produktflöden från affiliatenätverken varje natt, räknar rabatt mot LEGO:s ordinarie pris och pris per bit, och skriver resultatet till `site/data/deals.json`.

## Mappar

| Sökväg | Vad det är |
| --- | --- |
| `index.html` | Startsidan med kalkylator och guider |
| `sok.html` | Sök bland alla set, med temafilter. `#star-wars` förväljer ett tema och `#fynd` visar bara rabatter |
| `fynd.html` | Gammal adress, skickar vidare till `sok.html#fynd` |
| `set/` | En sida per set med alla priser och prishistorik. Skapas av `build.py` varje natt |
| `templates/set.html` | Mallen för setsidorna |
| `klossradar/pages.py` | Skapar setsidorna och `sitemap.xml` |
| `post_discord.py` | Postar nya fynd till Discord via webhook |
| `build.py` | Huvudskriptet som körs varje natt |
| `klossradar/feeds.py` | Läser CSV- och XML-flöden |
| `klossradar/rebrickable.py` | Hämtar antal bitar per sats |
| `config.json` | Vilka butiker och vilka kolumner i deras flöden |
| `sample/` | Exempelflöden med påhittade priser, för att testa |
| `.github/workflows/nightly.yml` | Kör skriptet automatiskt varje natt |

## Testa lokalt

Kräver Python 3.10 eller senare. Inga extra paket behövs.

```
python build.py --config sample/config.sample.json
```

## Koppla in riktiga flöden

1. När du är godkänd hos en butik, kopiera produktflödets URL från nätverket.
2. I GitHub: Settings → Secrets and variables → Actions → New repository secret.
3. Lägg in `FEED_LEGO`, `FEED_NETONNET`, `FEED_PROSHOP`, `REBRICKABLE_KEY` och `DISCORD_WEBHOOK`.
4. Kolla kolumnnamnen i flödet och rätta `fields` i `config.json` om de skiljer sig.
5. Kör under fliken Actions → "Uppdatera fynd varje natt" → Run workflow.

Flödes-URL:er och API-nycklar ska aldrig läggas direkt i koden, bara som secrets.

Kolumnnamnen i `config.json` är gissningar tills vi ser de riktiga flödena.

## Discord

Botten är en webhook, så du behöver ingen egen server eller bot-app.

1. Skapa en kanal, t.ex. #dagens-fynd, i din Discord-server.
2. Kanalinställningar → Integrationer → Webhooks → Ny webhook. Döp den till Klossradar och kopiera webhook-URL:en.
3. Spara URL:en som secret `DISCORD_WEBHOOK` i GitHub.

Varje natt postas upp till 5 fynd med minst 20 % rabatt. En sats postas igen bara om priset har sjunkit sedan förra gången. Testa utan att posta:

```
python post_discord.py --deals sample/out/deals.json --dry-run
```
