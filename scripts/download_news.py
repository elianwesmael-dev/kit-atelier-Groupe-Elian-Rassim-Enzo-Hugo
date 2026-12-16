"""Télécharge l'actualité des 7 pays du fonds depuis Google News (RSS) et
note le sentiment de chaque titre avec VADER.

Lancement (depuis la racine du projet) :
    pip install vaderSentiment      # une seule fois
    python3 scripts/download_news.py

Écrit data/news_articles.csv :
    country, date, title, source, url, sentiment

- Google News : gratuit, sans clé, une ou deux requêtes par pays (~10 s au total).
- On ne garde que les titres qui parlent vraiment du pays (ex. pas "New Mexico").
- sentiment = score VADER "compound" du titre, de -1 (très négatif) à +1 (très positif).
- Si un pays échoue, ses articles précédents sont conservés.
"""

import csv
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
except ImportError:  # message clair pour un débutant
    raise SystemExit("Il manque VADER. Lance d'abord :  pip install vaderSentiment")

RSS = "https://news.google.com/rss/search"
OUTPUT = Path(__file__).resolve().parent.parent / "data" / "news_articles.csv"
HEADER = ["country", "date", "title", "source", "url", "sentiment"]

MAX_PER_COUNTRY = 20   # titres gardés par pays (servent au score)
PAUSE = 2              # secondes entre deux requêtes, par politesse

ECONOMY = '(economy OR markets OR stocks OR inflation OR "central bank" OR currency OR trade OR growth)'

# Pour chaque pays : mots cherchés dans le titre (Google), mots exclus,
# et contrôle final du titre côté Python.
COUNTRIES = {
    "South Korea": {
        "intitle": ['"South Korea"', "Seoul", "KOSPI", '"Bank of Korea"'],
        "exclude": [],
        "check": r"South Korea|Seoul|KOSPI|Bank of Korea|Korean won|Samsung|SK Hynix|Hyundai",
    },
    "Taiwan": {
        "intitle": ["Taiwan", "Taiwanese", "TSMC", "TAIEX"],
        "exclude": [],
        "check": r"Taiwan|Taiwanese|Taipei|TSMC|TAIEX",
    },
    "Brazil": {
        "intitle": ["Brazil", "Brazilian", "Ibovespa"],
        "exclude": [],
        "check": r"Brazil|Brazilian|S[aã]o Paulo|Bovespa|Ibovespa|Petrobras",
    },
    "Mexico": {
        "intitle": ["Mexico", "Mexican", "Banxico"],
        "exclude": ['"New Mexico"'],
        "check": r"Mexico|Mexican|Banxico",
        "reject": r"New Mexico",
    },
    "India": {
        "intitle": ["India", "Indian", "Sensex", "Nifty"],
        "exclude": ['"Indian Ocean"'],
        "check": r"India|Indian|Sensex|Nifty|RBI|rupee",
        "reject": r"Indian Ocean|American Indian",
    },
    "United Arab Emirates": {
        "intitle": ["UAE", "Emirates", "Dubai", '"Abu Dhabi"'],
        "exclude": [],
        "check": r"UAE|Emirates|Emirati|Dubai|Abu Dhabi",
    },
    "Thailand": {
        "intitle": ["Thailand", "Thai", "Bangkok", "baht"],
        "exclude": [],
        "check": r"Thailand|Thai|Bangkok|baht",
    },
}

# Quelques mots de finance que VADER (outil généraliste) ne note pas ou mal.
FINANCE_WORDS = {
    "rally": 2.0, "rallies": 2.0, "surge": 2.0, "surges": 2.0, "soar": 2.2, "soars": 2.2,
    "jump": 1.5, "jumps": 1.5, "rebound": 1.5, "rebounds": 1.5, "gain": 1.5, "gains": 1.5,
    "upgrade": 1.5, "upgrades": 1.5, "record": 1.0, "boom": 1.8, "growth": 1.0,
    "fall": -1.5, "falls": -1.5, "drop": -1.5, "drops": -1.5, "slump": -2.0, "slumps": -2.0,
    "plunge": -2.5, "plunges": -2.5, "tumble": -2.0, "tumbles": -2.0, "slide": -1.5,
    "slides": -1.5, "selloff": -2.0, "sell-off": -2.0, "downgrade": -2.0, "downgrades": -2.0,
    "recession": -2.5, "default": -2.0, "tariff": -1.0, "tariffs": -1.0, "slowdown": -1.8,
}


def build_query(country, with_economy=True):
    rules = COUNTRIES[country]
    titles = " OR ".join(f"intitle:{word}" for word in rules["intitle"])
    query = f"({titles})"
    if with_economy:
        query += f" {ECONOMY}"
    for word in rules["exclude"]:
        query += f" -{word}"
    return query + " when:7d"


def rss_url(query):
    params = urllib.parse.urlencode({"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    return f"{RSS}?{params}"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (kit-atelier student project)"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def split_title(raw_title, source):
    """Google écrit 'Titre - Source' : on retire la source de la fin du titre."""
    title = " ".join(raw_title.split())
    if source and title.endswith(f" - {source}"):
        title = title[: -len(source) - 3]
    return title.strip()


def title_matches(country, title):
    rules = COUNTRIES[country]
    if rules.get("reject") and re.search(rules["reject"], title, re.IGNORECASE):
        return False
    return re.search(rf"\b({rules['check']})\b", title, re.IGNORECASE) is not None


def parse_rss(country, xml_bytes):
    """Renvoie une liste de dicts {date, title, source, url} filtrés et sans doublon."""
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.iter("item"):
        source_el = item.find("source")
        source = (source_el.text or "").strip() if source_el is not None else ""
        title = split_title(item.findtext("title", ""), source)
        if not title or not title_matches(country, title):
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate", "")).date().isoformat()
        except (TypeError, ValueError):
            continue
        items.append({"date": date, "title": title, "source": source,
                      "url": item.findtext("link", "").strip()})
    return items


def merge(*lists):
    """Fusionne, enlève les doublons de titres, trie du plus récent au plus ancien."""
    seen, merged = set(), []
    for article in (a for lst in lists for a in lst):
        key = article["title"].lower()
        if key not in seen:
            seen.add(key)
            merged.append(article)
    merged.sort(key=lambda a: a["date"], reverse=True)
    return merged[:MAX_PER_COUNTRY]


def make_analyzer():
    analyzer = SentimentIntensityAnalyzer()
    analyzer.lexicon.update(FINANCE_WORDS)
    return analyzer


def read_existing():
    if not OUTPUT.exists():
        return {}
    rows = {}
    with OUTPUT.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if "sentiment" in row:  # ignore l'ancien format GDELT
                rows.setdefault(row["country"], []).append(row)
    return rows


def main():
    analyzer = make_analyzer()
    old = read_existing()
    result, failures = {}, []

    for i, country in enumerate(COUNTRIES, start=1):
        print(f"[{i}/{len(COUNTRIES)}] {country}")
        try:
            articles = parse_rss(country, fetch(rss_url(build_query(country))))
            if len(articles) < 5:  # pas assez de titres "économie" : on élargit
                time.sleep(PAUSE)
                wider = parse_rss(country, fetch(rss_url(build_query(country, with_economy=False))))
                articles = merge(articles, wider)
            else:
                articles = merge(articles)
            rows = []
            for a in articles:
                score = analyzer.polarity_scores(a["title"])["compound"]
                rows.append({"country": country, **a, "sentiment": f"{score:.3f}"})
            result[country] = rows
            print(f"    {len(rows)} titres")
        except Exception as error:
            result[country] = old.get(country, [])
            failures.append(f"{country} : {error} -> {len(result[country])} titres précédents conservés")
        time.sleep(PAUSE)

    if not any(result.values()):
        print("Rien n'a pu être téléchargé : fichier existant laissé intact.")
        return

    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HEADER, extrasaction="ignore")
        writer.writeheader()
        for country in COUNTRIES:
            writer.writerows(result[country])

    print(f"Écrit : {sum(len(r) for r in result.values())} titres dans {OUTPUT.name}")
    for line in failures:
        print(f"  - Échec {line}")


if __name__ == "__main__":
    main()
