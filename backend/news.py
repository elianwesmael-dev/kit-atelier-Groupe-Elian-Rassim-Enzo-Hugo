"""Veille d'actualité : résume data/news_articles.csv pays par pays.

Pour chaque pays :
- sentiment : moyenne des scores VADER des titres (de -1 à +1), ou None ;
- label : "positif" (> 0.05), "négatif" (< -0.05), sinon "neutre" ;
- positive_share / negative_share : part des titres positifs / négatifs ;
- articles : les 5 titres les plus récents.

Bibliothèque standard uniquement.
"""

import csv
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "news_articles.csv"
THRESHOLD = 0.05   # seuil habituel de VADER
SHOWN = 5          # titres affichés par pays

SOURCE_NOTE = (
    "Titres : Google News (7 derniers jours). Sentiment : score VADER des titres, "
    "de -1 (très négatif) à +1 (très positif). Indicateur automatique et indicatif."
)


def sentiment_label(score):
    if score is None:
        return None
    if score > THRESHOLD:
        return "positif"
    if score < -THRESHOLD:
        return "négatif"
    return "neutre"


def summarize_country(country, rows):
    scores = [float(r["sentiment"]) for r in rows]
    n = len(scores)
    average = round(sum(scores) / n, 3) if n else None
    rows = sorted(rows, key=lambda r: r["date"], reverse=True)
    return {
        "country": country,
        "count": n,
        "sentiment": average,
        "label": sentiment_label(average),
        "positive_share": round(sum(s > THRESHOLD for s in scores) / n, 3) if n else None,
        "negative_share": round(sum(s < -THRESHOLD for s in scores) / n, 3) if n else None,
        "articles": [
            {
                "title": r["title"],
                "date": r["date"],
                "source": r["source"],
                "url": r["url"],
                "sentiment": float(r["sentiment"]),
            }
            for r in rows[:SHOWN]
        ],
    }


def load_news_data(path=None):
    path = Path(path) if path else DEFAULT_PATH
    empty = {"available": False, "updated": None, "note": SOURCE_NOTE, "countries": []}
    if not path.exists():
        return empty

    by_country = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("sentiment") in (None, ""):
                continue
            by_country.setdefault(row["country"], []).append(row)

    if not by_country:
        return empty

    countries = [summarize_country(c, rows) for c, rows in by_country.items()]
    updated = max(a["date"] for rows in by_country.values() for a in rows)
    return {"available": True, "updated": updated, "note": SOURCE_NOTE, "countries": countries}
