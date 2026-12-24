"""Veille d'actualité : résume data/news_articles.csv pays par pays.

Pour chaque pays :
- balance (solde d'opinion) = part de titres positifs - part de titres négatifs,
  comme dans les enquêtes de conjoncture ; c'est l'indicateur principal ;
- label : "positif" si solde > +10 %, "négatif" si solde < -10 %, sinon "neutre" ;
- sentiment : moyenne des scores des titres (de -1 à +1), pour information ;
- trend : évolution du solde par rapport au relevé d'au moins 5 jours plus tôt
  (data/news_history.csv), "up" / "down" / "stable", ou None sans historique ;
- articles : les 5 titres les plus récents.

Bibliothèque standard uniquement.
"""

import csv
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DEFAULT_ARTICLES = DATA / "news_articles.csv"
DEFAULT_HISTORY = DATA / "news_history.csv"

BALANCE_THRESHOLD = 0.10   # solde au-delà duquel un pays est positif / négatif
TREND_THRESHOLD = 0.10     # variation du solde jugée significative (10 points)
TREND_MIN_DAYS = 5         # écart minimal avec le relevé de comparaison
TITLE_THRESHOLD = 0.05     # pour les anciens fichiers sans colonne label
SHOWN = 5


def note(model):
    return (f"Titres : Google News (7 derniers jours). Chaque titre est classé positif, neutre ou "
            f"négatif par {model}. Solde d'opinion = part de titres positifs - part de titres "
            f"négatifs. Indicateur automatique et indicatif.")


def balance_label(balance):
    if balance is None:
        return None
    if balance > BALANCE_THRESHOLD:
        return "positif"
    if balance < -BALANCE_THRESHOLD:
        return "négatif"
    return "neutre"


def title_label(row):
    if row.get("label"):
        return row["label"]
    s = float(row["sentiment"])
    return "positif" if s > TITLE_THRESHOLD else "négatif" if s < -TITLE_THRESHOLD else "neutre"


def read_rows(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def previous_balance(history, country, latest_run):
    """Solde du relevé le plus récent datant d'au moins TREND_MIN_DAYS jours."""
    if latest_run is None:
        return None
    limit = (date.fromisoformat(latest_run) - timedelta(days=TREND_MIN_DAYS)).isoformat()
    older = [r for r in history if r["country"] == country and r["run_date"] <= limit]
    if not older:
        return None
    return float(max(older, key=lambda r: r["run_date"])["balance"])


def trend_of(delta):
    if delta is None:
        return None
    if delta > TREND_THRESHOLD:
        return "up"
    if delta < -TREND_THRESHOLD:
        return "down"
    return "stable"


def summarize_country(country, rows, history, latest_run):
    n = len(rows)
    labels = [title_label(r) for r in rows]
    pos, neg = labels.count("positif"), labels.count("négatif")
    balance = round((pos - neg) / n, 3)
    before = previous_balance(history, country, latest_run)
    delta = round(balance - before, 3) if before is not None else None
    rows = sorted(rows, key=lambda r: r["date"], reverse=True)
    return {
        "country": country,
        "count": n,
        "positive_count": pos,
        "negative_count": neg,
        "positive_share": round(pos / n, 3),
        "negative_share": round(neg / n, 3),
        "balance": balance,
        "label": balance_label(balance),
        "sentiment": round(sum(float(r["sentiment"]) for r in rows) / n, 3),
        "previous_balance": before,
        "trend_delta": delta,
        "trend": trend_of(delta),
        "articles": [
            {"title": r["title"], "date": r["date"], "source": r["source"], "url": r["url"],
             "sentiment": float(r["sentiment"]), "label": title_label(r)}
            for r in rows[:SHOWN]
        ],
    }


def load_news_data(path=None, history_path=None):
    articles_path = Path(path) if path else DEFAULT_ARTICLES
    history_path = Path(history_path) if history_path else DEFAULT_HISTORY
    history = read_rows(history_path)
    model = history[-1]["model"] if history and history[-1].get("model") else "VADER"
    empty = {"available": False, "updated": None, "model": model, "note": note(model), "countries": []}

    by_country = {}
    for row in read_rows(articles_path):
        if row.get("sentiment") not in (None, ""):
            by_country.setdefault(row["country"], []).append(row)
    if not by_country:
        return empty

    latest_run = max((r["run_date"] for r in history), default=None)
    countries = [summarize_country(c, rows, history, latest_run) for c, rows in by_country.items()]
    updated = max(r["date"] for rows in by_country.values() for r in rows)
    return {"available": True, "updated": updated, "model": model, "note": note(model),
            "countries": countries}
