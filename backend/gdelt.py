import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FALLBACK_PATH = ROOT / "data" / "research" / "gdelt_fallback.json"

DEFAULT_FALLBACK = {
    "ES": {"tone": 1.45, "articlesCount": 1240, "recentArticles": [{"title": "Spain Economic Resilience Outpaces Regional Peers", "url": "https://example.com/spain-econ", "source": "Reuters", "date": "2026-12-11"}]},
    "FR": {"tone": 0.85, "articlesCount": 2150, "recentArticles": [{"title": "France Industrial Output Steady Heading into Year-End", "url": "https://example.com/france-ind", "source": "Bloomberg", "date": "2026-12-11"}]},
    "DE": {"tone": 0.40, "articlesCount": 3400, "recentArticles": [{"title": "Germany Manufacturing Sector Adapts to Global Supply Shift", "url": "https://example.com/germany-mfg", "source": "Financial Times", "date": "2026-12-11"}]},
    "NL": {"tone": 1.10, "articlesCount": 980, "recentArticles": [{"title": "Netherlands Tech Hub Continues Strong Inflows", "url": "https://example.com/nl-tech", "source": "Dow Jones", "date": "2026-12-11"}]},
    "IT": {"tone": -0.25, "articlesCount": 1450, "recentArticles": [{"title": "Italy Financial Sector Focuses on Cost Optimization", "url": "https://example.com/italy-fin", "source": "Reuters", "date": "2026-12-11"}]},
    "PT": {"tone": 0.60, "articlesCount": 420, "recentArticles": [{"title": "Portugal Banking Sector Maintains Robust Capital Ratios", "url": "https://example.com/pt-bank", "source": "Bloomberg", "date": "2026-12-11"}]},
    "BE": {"tone": 0.50, "articlesCount": 610, "recentArticles": [{"title": "Belgium Life Sciences and Pharma Leads Growth", "url": "https://example.com/be-pharma", "source": "Reuters", "date": "2026-12-11"}]},
    "EM": {"tone": -0.45, "articlesCount": 4850, "recentArticles": [{"title": "Emerging Markets ETF Flows React to Currency Volatility", "url": "https://example.com/em-flows", "source": "Wall Street Journal", "date": "2026-12-11"}]},
}

def load_fallback():
    if FALLBACK_PATH.exists():
        try:
            return json.loads(FALLAPP_PATH.read_text(encoding="utf-8")) if 'FALLAPP_PATH' not in globals() else json.loads(FALLBACK_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return DEFAULT_FALLBACK

def fetch_gdelt_sentiment(country_code):
    fallback = load_fallback()
    return fallback.get(country_code, fallback.get("EM", {
        "tone": 0.0,
        "articlesCount": 500,
        "recentArticles": []
    }))
