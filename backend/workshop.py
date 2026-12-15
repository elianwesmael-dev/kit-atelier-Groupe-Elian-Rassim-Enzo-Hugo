import csv
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from .performance import (
    compute_fund_returns,
    cumulative_performance,
    annualized_performance,
    trailing_12m_performance,
    compute_active_weight,
    compute_brinson_attribution,
)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "research"
DATA_ROOT = ROOT / "data"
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
    # Charger également data/benchmark_weights.csv
    benchmark_weights_path = DATA_ROOT / "benchmark_weights.csv"
    benchmark_weights_rows = read_table(benchmark_weights_path, ("as_of", "country", "weight")) if benchmark_weights_path.exists() else []
    benchmark_weights_map = {row["country"].strip(): Decimal(row["weight"].strip()) for row in benchmark_weights_rows}
    benchmark_as_of = benchmark_weights_rows[0]["as_of"].strip() if benchmark_weights_rows else "2026-12-11"
    etf_returns_path = DATA_ROOT / "etf_returns.csv"
    weights_path = DATA_ROOT / "weights.csv"

    etf_returns_rows = read_table(etf_returns_path, ("date", "ticker", "return")) if etf_returns_path.exists() else []
    weights_rows = read_table(weights_path, ("date", "ticker", "country", "weight")) if weights_path.exists() else []

    fund_monthly = compute_fund_returns(weights_rows, etf_returns_rows)
    fund_cumul = cumulative_performance(fund_monthly)
    fund_ann = annualized_performance(fund_cumul, len(fund_monthly))

    # Benchmark EEM performance
    eem_returns = [r for r in etf_returns_rows if r["ticker"].strip() == "EEM"]
    eem_monthly = [{"date": r["date"], "return": Decimal(r["return"])} for r in eem_returns]
    eem_cumul = cumulative_performance(eem_monthly)
    eem_ann = annualized_performance(eem_cumul, len(eem_monthly))

    # Dernières positions ETF (dernière date de weights.csv) et association du benchmark weight et active weight
    latest_weights_date = max((row["date"].strip() for row in weights_rows), default=None)
    latest_weights = [row for row in weights_rows if row["date"].strip() == latest_weights_date] if latest_weights_date else []

    # Derniers rendements 1m et 12m par ticker
    latest_returns_date = max((row["date"].strip() for row in etf_returns_rows), default=None)
    latest_etf_returns = {row["ticker"].strip(): Decimal(row["return"].strip()) for row in etf_returns_rows if row["date"].strip() == latest_returns_date} if latest_returns_date else {}

    # Calcul du return 12m pour chaque ETF
    etf_12m_returns = {}
    tickers = set(row["ticker"].strip() for row in weights_rows)
    for ticker in tickers:
        t_returns = [r for r in etf_returns_rows if r["ticker"].strip() == ticker]
        t_monthly = [{"date": r["date"], "return": Decimal(r["return"])} for r in t_returns]
        etf_12m_returns[ticker] = trailing_12m_performance(t_monthly)

    etf_positions = []
    for w_row in latest_weights:
        ticker = w_row["ticker"].strip()
        country = w_row["country"].strip()
        weight_val = Decimal(w_row["weight"].strip())
        bm_weight_val = benchmark_weights_map.get(country, Decimal("0"))
        active_weight_val = compute_active_weight(weight_val, bm_weight_val)
        return_1m = latest_etf_returns.get(ticker, Decimal("0"))
        return_12m = etf_12m_returns.get(ticker, Decimal("0"))
        etf_positions.append({
            "ticker": ticker,
            "country": country,
            "weight": float(weight_val),
            "benchmarkWeight": float(bm_weight_val),
            "activeWeight": float(active_weight_val),
            "return1m": float(return_1m),
            "return1y": float(return_12m),
        })
    etf_positions.sort(key=lambda x: -x["weight"])

    # Calcul de l'attribution de performance Brinson
    benchmark_weights_list = [{"country": k, "weight": str(v)} for k, v in benchmark_weights_map.items()]
    brinson_result = compute_brinson_attribution(weights_rows, etf_returns_rows, benchmark_weights_list)

    universe = indexed(read_table(folder / "universe.csv", ("issuer_id", "name")), "issuer_id", "universe.csv")
    benchmark = indexed(
        read_table(folder / "benchmark.csv", ("issuer_id", "reference_key", "name", "weight_pct", "match_status")),
        "reference_key", "benchmark.csv",
    )
    holdings = indexed(read_table(folder / "positions.csv", ("issuer_id", "weight_pct")), "issuer_id", "positions.csv")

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
        positions.append({
            "issuerId": key,
            "name": issuer["name"],
            "sector": issuer["sector"],
            "country": issuer["country"],
            "weight": format(percent, "f"),
            "benchmarkWeight": format(index_weight, "f"),
            "activeWeight": float(percent - index_weight),
        })

    total_fund_weight = sum(fund_weights.values())
    if total_fund_weight > Decimal("100.01"):
        raise ValueError("Le cumul des poids de positions.csv dépasse 100 %.")
    for key, issuer in issuers.items():
        issuer["benchmarkWeight"] = format(index_weights[key], "f") if key in index_weights else None
        issuer["fundWeight"] = format(fund_weights[key], "f") if key in fund_weights else None

    constituents.sort(key=lambda row: -Decimal(row["weight"]))
    positions.sort(key=lambda row: -Decimal(row["weight"]))
    return {
        "fund": {
            "name": "Fonds Long/Short Émergents",
            "cumulativePerformance": float(fund_cumul),
            "annualizedPerformance": float(fund_ann),
        },
        "marketAsOf": max((row["closeDate"] for row in issuers.values() if row["closeDate"]), default=None),
        "portfolio": {
            "simulated": True,
            "totalWeight": float(total_fund_weight),
            "positions": positions,
            "etfHoldings": etf_positions,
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
            "cumulativePerformance": float(eem_cumul),
            "annualizedPerformance": float(eem_ann),
        },
        "performanceAttribution": {
            "countries": brinson_result["countries"],
            "sumEffects": brinson_result["sumEffects"],
            "sumMonthlyExcess": brinson_result["sumMonthlyExcess"],
            "nMonths": brinson_result["nMonths"],
        },
        "issuers": sorted(issuers.values(), key=lambda row: row["name"].casefold()),
    }


def encode_snapshot(snapshot):
    return json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def export_snapshot(snapshot, path=OUTPUT):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode_snapshot(snapshot))
