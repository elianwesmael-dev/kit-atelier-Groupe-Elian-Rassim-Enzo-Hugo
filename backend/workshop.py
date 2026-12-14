import csv
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from backend.gdelt import fetch_gdelt_sentiment
from backend.quant import read_em_etfs, compute_quantitative_scores

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "research"
OUTPUT = ROOT / "dist" / "api" / "workshop.json"

ISSUER_FIELDS = {
    "isin": "isin",
    "sector": "sector",
    "country": "country",
    "currency": "currency",
    "close": "close",
    "closeDate": "closeDate",
    "return1m": "return1mPercent",
    "return1y": "return1yPercent",
    "vsBenchmark": "vsBenchmarkPoints",
    "vsBenchmarkSince": "vsBenchmarkSince",
    "marketCap": "marketCap",
    "evToEbitda": "evToEbitda",
    "netDebtToEbitda": "netDebtToEbitda",
    "revenueGrowth": "revenueGrowthPercent",
    "operatingMargin": "operatingMarginPercent",
}
NEWS_FIELDS = {
    "title": "news.latest.title",
    "date": "news.latest.publishedAt",
    "publisher": "news.latest.publisher",
    "url": "news.latest.url",
}


def read_table(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        headers = reader.fieldnames or []
        if not set(columns).issubset(headers) or len(headers) != len(set(headers)):
            raise ValueError(f"{path.name} ne contient pas les colonnes attendues.")
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path.name} est vide.")
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{path.name} contient une ligne mal formée.")
    return rows


def indexed(rows, field, filename):
    result = {}
    for row in rows:
        key = row[field].strip()
        if not key or key in result:
            raise ValueError(f"Identifiant manquant ou en double dans {filename} ({key}).")
        result[key] = row
    return result


def weight(row, filename, key):
    try:
        value = Decimal(row["weight_pct"].strip())
    except InvalidOperation as error:
        raise ValueError(f"Poids invalide dans {filename} ({key}).") from error
    if not value.is_finite() or not 0 <= value <= 100:
        raise ValueError(f"Poids invalide dans {filename} ({key}).")
    return value


def fields(row, mapping):
    return {key: row.get(column, "").strip() or None for key, column in mapping.items()}


def exposure(positions, constituents, field):
    fund_weights = defaultdict(Decimal)
    index_weights = defaultdict(Decimal)
    for position in positions:
        fund_weights[position[field]] += Decimal(position["weight"])
    for row in constituents:
        index_weights[row[field]] += Decimal(row["weight"])

    return [
        {
            "key": key,
            "fundWeight": float(fund_weights[key]),
            "benchmarkWeight": float(index_weights[key]),
            "activeWeight": float(fund_weights[key] - index_weights[key]),
        }
        for key in sorted(
            fund_weights.keys() | index_weights.keys(),
            key=lambda key: (-max(fund_weights[key], index_weights[key]), key or ""),
        )
    ]


def load_workshop(folder=DATA_DIR):
    universe = indexed(read_table(folder / "universe.csv", ("issuer_id", "name")), "issuer_id", "universe.csv")
    benchmark = indexed(
        read_table(folder / "benchmark.csv", ("issuer_id", "reference_key", "name", "weight_pct", "match_status")),
        "reference_key", "benchmark.csv",
    )
    holdings = indexed(read_table(folder / "positions.csv", ("issuer_id", "weight_pct")), "issuer_id", "positions.csv")
    decisions_rows = read_table(folder / "decisions.csv", ("issuer_id", "direction", "thesis", "exposure_impact")) if (folder / "decisions.csv").exists() else []
    decisions_map = indexed(decisions_rows, "issuer_id", "decisions.csv") if decisions_rows else {}

    issuers = {}
    for key, row in universe.items():
        news = fields(row, NEWS_FIELDS)
        issuers[key] = {
            "id": key, "name": row["name"].strip(), **fields(row, ISSUER_FIELDS),
            "news": news if news["title"] else None,
        }

    index_weights = defaultdict(Decimal)
    constituents = []
    for key, row in benchmark.items():
        issuer_id = row["issuer_id"].strip()
        status = row["match_status"].strip()
        matched = status == "resolved" and issuer_id in issuers
        if not matched and (status != "unresolved" or issuer_id):
            raise ValueError(f"Rapprochement invalide dans benchmark.csv ({issuer_id or key}).")
        percent = weight(row, "benchmark.csv", key)
        issuer = issuers.get(issuer_id)
        if matched:
            index_weights[issuer_id] += percent
        constituents.append({
            "issuerId": issuer_id or None,
            "name": issuer["name"] if issuer else row["name"].strip(),
            "weight": format(percent, "f"),
            "currency": row.get("currency", "").strip() or None,
            "sector": issuer["sector"] if issuer else None,
            "country": issuer["country"] if issuer else None,
            "reason": row.get("exception", "").strip() or None,
        })

    positions = []
    fund_weights = {}
    for key, row in holdings.items():
        if key not in issuers:
            raise ValueError(f"Émetteur absent de universe.csv dans positions.csv ({key}).")
        percent = weight(row, "positions.csv", key)
        if percent == 0:
            raise ValueError(f"Poids nul dans positions.csv ({key}).")
        fund_weights[key] = percent
        issuer = issuers[key]
        index_weight = index_weights.get(key, Decimal(0))
        decision = decisions_map.get(key)
        if not decision:
            raise ValueError(f"Émetteur absent de decisions.csv dans positions.csv ({key}).")
        positions.append({
            "issuerId": key,
            "name": issuer["name"],
            "sector": issuer["sector"],
            "country": issuer["country"],
            "weight": format(percent, "f"),
            "benchmarkWeight": format(index_weight, "f"),
            "activeWeight": float(percent - index_weight),
            "direction": decision["direction"].strip(),
            "thesis": decision["thesis"].strip(),
            "exposureImpact": decision["exposure_impact"].strip(),
        })

    total_fund_weight = sum(fund_weights.values())
    if total_fund_weight > Decimal("100.01"):
        raise ValueError("Le cumul des poids de positions.csv dépasse 100 %.")
    for key, issuer in issuers.items():
        issuer["benchmarkWeight"] = format(index_weights[key], "f") if key in index_weights else None
        issuer["fundWeight"] = format(fund_weights[key], "f") if key in fund_weights else None

    # GDELT sentiment integration for countries and portfolio positions
    gdelt_cache = {}
    em_etfs_data = read_em_etfs()
    country_keys = set(issuer["country"] for issuer in issuers.values() if issuer["country"]) | set(pos["country"] for pos in positions if pos["country"])
    for c_code in country_keys:
        gdelt_cache[c_code] = fetch_gdelt_sentiment(c_code)
    gdelt_cache["EM"] = fetch_gdelt_sentiment("EM")

    for pos in positions:
        c_code = pos.get("country")
        g_data = gdelt_cache.get(c_code, gdelt_cache["EM"])
        pos["gdelt"] = g_data
        etf_row = em_etfs_data.get(c_code, em_etfs_data.get("EM", {
            "country_code": c_code or "EM", "country_name": pos.get("name", "Unknown"), "etf_ticker": "ETF",
            "price_local": 100.0, "return_1m": 0.0, "return_3m": 0.0, "return_6m": 0.0, "return_12m": 0.0,
            "return_12m_1m": 0.0, "dist_mm50": 0.0, "dist_mm200": 0.0, "annual_volatility": 15.0, "max_drawdown": -10.0,
            "gdp_growth": 2.0, "inflation_yop": 2.0, "policy_rate": 3.0, "real_rate": 0.0, "fx_change_1m": 0.0
        }))
        pos["quant"] = compute_quantitative_scores(etf_row, g_data)

    constituents.sort(key=lambda row: -Decimal(row["weight"]))
    positions.sort(key=lambda row: -Decimal(row["weight"]))
    return {
        "fund": {"name": "Model portfolio"},
        "marketAsOf": max((row["closeDate"] for row in issuers.values() if row["closeDate"]), default=None),
        "portfolio": {
            "simulated": True,
            "totalWeight": float(total_fund_weight),
            "positions": positions,
            "exposures": {
                "sectors": exposure(positions, constituents, "sector"),
                "countries": exposure(positions, constituents, "country"),
            },
        },
        "benchmark": {
            "name": "Reference index",
            "asOf": "2026-12-10",
            "totalWeight": float(sum(Decimal(row["weight"]) for row in constituents)),
            "matched": sum(row["issuerId"] is not None for row in constituents),
            "constituents": constituents,
        },
        "issuers": sorted(issuers.values(), key=lambda row: row["name"].casefold()),
    }


def encode_snapshot(snapshot):
    return json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def export_snapshot(snapshot, path=OUTPUT):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode_snapshot(snapshot))
