"""Télécharge l'actualité des 7 pays du fonds depuis Google News (RSS) et
note chaque titre avec FinBERT, un modèle de langage spécialisé en finance.

Lancement (depuis la racine du projet) :
    python3 -m pip install transformers torch     # une seule fois
    python3 scripts/download_news.py

Écrit :
    data/news_articles.csv : country, date, title, source, url, sentiment, label
    data/news_history.csv  : une ligne par pays et par lancement (pour la tendance)

- Google News : gratuit, sans clé, une ou deux requêtes par pays.
- Un titre qui cite plusieurs pays n'est rattaché qu'au pays cité en premier.
- Les titres hors sujet (sport, cinéma...) sont écartés.
- sentiment = P(positif) - P(négatif) selon FinBERT, de -1 à +1 ;
  label = la classe la plus probable (positif / négatif / neutre).
- Si FinBERT n'est pas installé, le script utilise VADER (plus simple) et le signale.
"""

import csv
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path

RSS = "https://news.google.com/rss/search"
DATA = Path(__file__).resolve().parent.parent / "data"
ARTICLES_FILE = DATA / "news_articles.csv"
HISTORY_FILE = DATA / "news_history.csv"
ARTICLES_HEADER = ["country", "date", "title", "source", "url", "sentiment", "label"]
HISTORY_HEADER = ["run_date", "country", "count", "sentiment", "balance", "model"]

MAX_PER_COUNTRY = 20   # titres gardés par pays (servent au score)
PAUSE = 2              # secondes entre deux requêtes, par politesse
SIMILARITY = 0.7       # part de mots communs au-delà de laquelle deux titres sont des doublons
MAX_PER_SOURCE = 3     # titres au maximum d'un même média par pays

ECONOMY = '(economy OR markets OR stocks OR inflation OR "central bank" OR currency OR trade OR growth OR exports)'

# Titres écartés quel que soit le pays : sport, divertissement.
NOISE = (r"cricket|football|soccer|tennis|golf|rugby|badminton|volleyball|vs\.?|"
         r"prediction market|recipe|cuisine|movie|film|concert|netflix|k-pop|box office")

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
        # Plus strict : "Thai" seul attrape trop de sujets hors économie.
        "intitle": ["Thailand", "baht", '"Bank of Thailand"', '"Thai stocks"', '"Thai economy"'],
        "exclude": [],
        "check": r"Thailand|baht|Bank of Thailand|Thai (stocks|shares|economy|exports|government|central bank)|SET index",
    },
}


# ---------------------------------------------------------------- recherche

def build_query(country, with_economy=True):
    rules = COUNTRIES[country]
    query = "(" + " OR ".join(f"intitle:{w}" for w in rules["intitle"]) + ")"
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


def first_match(country, title):
    """Position du premier mot du pays dans le titre, ou None s'il n'y est pas."""
    rules = COUNTRIES[country]
    if rules.get("reject") and re.search(rules["reject"], title, re.IGNORECASE):
        return None
    match = re.search(rf"\b({rules['check']})\b", title, re.IGNORECASE)
    return match.start() if match else None


def is_noise(title):
    return re.search(rf"\b({NOISE})\b", title, re.IGNORECASE) is not None


def parse_rss(country, xml_bytes):
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.iter("item"):
        source_el = item.find("source")
        source = (source_el.text or "").strip() if source_el is not None else ""
        title = split_title(item.findtext("title", ""), source)
        if not title or first_match(country, title) is None or is_noise(title):
            continue
        try:
            day = parsedate_to_datetime(item.findtext("pubDate", "")).date().isoformat()
        except (TypeError, ValueError):
            continue
        items.append({"date": day, "title": title, "source": source,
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
    return merged


def words(title):
    """Mots d'un titre, sans ponctuation ni mention '(2nd LD)' des agences."""
    title = re.sub(r"^\([^)]*\)\s*", "", title.lower()).replace(".", "")
    return set(re.findall(r"[a-z0-9]+", title))


def drop_near_duplicates(articles):
    """Retire les titres presque identiques et limite le poids d'une seule source."""
    kept, per_source = [], {}
    for article in articles:
        current = words(article["title"])
        duplicate = any(
            len(current & words(k["title"])) >= SIMILARITY * len(current | words(k["title"]))
            for k in kept
        )
        if duplicate or per_source.get(article["source"], 0) >= MAX_PER_SOURCE:
            continue
        per_source[article["source"]] = per_source.get(article["source"], 0) + 1
        kept.append(article)
    return kept


def assign_to_main_country(by_country):
    """Un titre présent dans plusieurs pays n'est gardé que pour le pays cité en premier."""
    owner = {}
    for country, articles in by_country.items():
        for article in articles:
            key = article["title"].lower()
            position = first_match(country, article["title"])
            if key not in owner or position < owner[key][1]:
                owner[key] = (country, position)
    return {
        country: [a for a in articles if owner[a["title"].lower()][0] == country]
        for country, articles in by_country.items()
    }


# ---------------------------------------------------------------- sentiment

LABELS = {"positive": "positif", "negative": "négatif", "neutral": "neutre"}

# Règle économique : FinBERT lit parfois "inflation hits highest" comme une bonne nouvelle.
BAD_INDICATOR = r"(inflation|unemployment|jobless(ness)?|deficit)"
UP = r"(accelerat\w*|surg\w*|ris(es|ing|e)|jump\w*|climb\w*|soar\w*|spik\w*|highest|higher|high|above target|widen\w*|breach\w*|exceed\w*|tops|topped)"
DOWN = r"(slow\w*|eas(es|ed|ing|e)|cool\w*|fall\w*|fell|drop\w*|declin\w*|lowest|lower|low|narrow\w*)"
GAP = r"(\W+[\w%]+){0,3}?\W+"   # au plus 3 mots entre l'indicateur et le verbe


def near(title, direction):
    pattern = rf"\b{BAD_INDICATOR}{GAP}{direction}\b|\b{direction}{GAP}{BAD_INDICATOR}\b"
    return re.search(pattern, title, re.IGNORECASE) is not None


def economic_rule(title, sentiment, label):
    """Corrige le classement quand un mauvais indicateur monte ou baisse clairement."""
    up, down = near(title, UP), near(title, DOWN)
    if up and not down:
        return -0.5, "négatif"
    if down and not up:
        return 0.5, "positif"
    return sentiment, label


def make_scorer():
    """Renvoie (fonction de notation, nom du modèle)."""
    try:
        from transformers import pipeline
    except ImportError:
        return make_vader_scorer()

    print("Chargement de FinBERT (la première fois, téléchargement d'environ 400 Mo)...")
    classifier = pipeline("text-classification", model="ProsusAI/finbert", top_k=None, truncation=True)

    def score(titles):
        results = []
        for output in classifier(titles, batch_size=16):
            if isinstance(output, dict):
                output = [output]
            probs = {d["label"].lower(): d["score"] for d in output}
            sentiment = probs.get("positive", 0.0) - probs.get("negative", 0.0)
            results.append((sentiment, LABELS[max(probs, key=probs.get)]))
        return results

    return score, "FinBERT"


def make_vader_scorer():
    try:
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    except ImportError:
        raise SystemExit("Installe FinBERT :  python3 -m pip install transformers torch")
    print("ATTENTION : FinBERT non installé, utilisation de VADER (moins précis).")
    analyzer = SentimentIntensityAnalyzer()

    def score(titles):
        results = []
        for title in titles:
            s = analyzer.polarity_scores(title)["compound"]
            results.append((s, "positif" if s > 0.05 else "négatif" if s < -0.05 else "neutre"))
        return results

    return score, "VADER"


# ---------------------------------------------------------------- fichiers

def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def summary_row(run_date, country, rows, model):
    n = len(rows)
    pos = sum(r["label"] == "positif" for r in rows)
    neg = sum(r["label"] == "négatif" for r in rows)
    mean = sum(float(r["sentiment"]) for r in rows) / n
    return {"run_date": run_date, "country": country, "count": n,
            "sentiment": f"{mean:.3f}", "balance": f"{(pos - neg) / n:.3f}", "model": model}


def update_history(history, new_rows):
    """Ajoute les lignes du jour ; relancer le même jour remplace au lieu de dupliquer."""
    replaced = {(r["run_date"], r["country"]) for r in new_rows}
    kept = [r for r in history if (r["run_date"], r["country"]) not in replaced]
    return sorted(kept + new_rows, key=lambda r: (r["run_date"], r["country"]))


# ---------------------------------------------------------------- programme

def main():
    old_by_country = {}
    for row in read_csv(ARTICLES_FILE):
        if row.get("label"):  # n'accepte que le format actuel
            old_by_country.setdefault(row["country"], []).append(row)

    fetched, failures = {}, []
    for i, country in enumerate(COUNTRIES, start=1):
        print(f"[{i}/{len(COUNTRIES)}] {country}")
        try:
            articles = parse_rss(country, fetch(rss_url(build_query(country))))
            if len(articles) < 8:  # pas assez de titres "économie" : on élargit
                time.sleep(PAUSE)
                articles = merge(articles, parse_rss(country, fetch(rss_url(build_query(country, False)))))
            fetched[country] = merge(articles)
        except Exception as error:
            failures.append(f"{country} : {error}")
        time.sleep(PAUSE)

    fetched = assign_to_main_country(fetched)
    fetched = {c: drop_near_duplicates(a)[:MAX_PER_COUNTRY] for c, a in fetched.items()}

    score, model = make_scorer()
    titles = [a["title"] for c in fetched for a in fetched[c]]
    scores = iter(score(titles)) if titles else iter([])

    result = {}
    for country in COUNTRIES:
        if country in fetched and fetched[country]:
            result[country] = []
            for article in fetched[country]:
                sentiment, label = economic_rule(article["title"], *next(scores))
                result[country].append({"country": country, **article,
                                        "sentiment": f"{sentiment:.3f}", "label": label})
        else:
            result[country] = old_by_country.get(country, [])
            if country in fetched:
                failures.append(f"{country} : aucun titre pertinent")

    if not any(result.values()):
        print("Rien n'a pu être téléchargé : fichiers existants laissés intacts.")
        return

    DATA.mkdir(exist_ok=True)
    write_csv(ARTICLES_FILE, ARTICLES_HEADER, [r for c in COUNTRIES for r in result[c]])

    today = date.today().isoformat()
    new_history = [summary_row(today, c, result[c], model) for c in COUNTRIES if c in fetched and result[c]]
    write_csv(HISTORY_FILE, HISTORY_HEADER, update_history(read_csv(HISTORY_FILE), new_history))

    print(f"Modèle : {model}")
    for country in COUNTRIES:
        rows = result[country]
        if rows:
            s = summary_row(today, country, rows, model)
            print(f"  {country:22s} {s['count']:>3} titres  solde {float(s['balance']):+.0%}")
    for line in failures:
        print(f"  - Échec {line} (titres précédents conservés)")


if __name__ == "__main__":
    main()
