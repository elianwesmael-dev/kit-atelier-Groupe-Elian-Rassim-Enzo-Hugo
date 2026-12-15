#!/usr/bin/env python3
"""
Télécharge les cours journaliers ajustés des ETF pays émergents et du benchmark via yfinance,
calcule les rendements mensuels (fin de mois, sans valeurs manquantes),
et génère un portefeuille équipondéré rééquilibré mensuellement (poids en décimal,
où le poids décidé à la fin du mois t s'applique au rendement du mois t+1).
"""

import csv
import urllib.request
import json
from datetime import datetime, timezone
from pathlib import Path

from config import TICKERS_CONFIG, ATTRIBUTION_TICKERS_CONFIG, BENCHMARK_TICKER, START_DATE

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RETURNS_PATH = DATA_DIR / "etf_returns.csv"
WEIGHTS_PATH = DATA_DIR / "weights.csv"


def download_yf_history(ticker, start_date):
    start_ts = int(datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    end_ts = int(datetime.now(timezone.utc).timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1={start_ts}&period2={end_ts}&interval=1d&events=div,split"
    
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    )
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"Erreur de téléchargement pour {ticker}: {e}")

    result = data["chart"]["result"]
    if not result:
        raise ValueError(f"Pas de données pour le ticker {ticker}")
    
    res = result[0]
    timestamps = res["timestamp"]
    adjclose = res["indicators"]["adjclose"][0]["adjclose"]
    
    daily_prices = {}
    for ts, adj in zip(timestamps, adjclose):
        if adj is not None:
            dt = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
            daily_prices[dt] = float(adj)
            
    return daily_prices


def get_monthly_prices(daily_prices):
    months = {}
    for dt_str, price in sorted(daily_prices.items()):
        month_key = dt_str[:7]
        months[month_key] = (dt_str, price)
        
    current_month = datetime.now(timezone.utc).strftime("%Y-%m-%d")[:7]
    monthly_prices = {}
    for m, (dt, price) in months.items():
        if m < current_month:
            monthly_prices[m] = (dt, price)
            
    return monthly_prices


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    all_tickers = list(TICKERS_CONFIG.keys()) + list(ATTRIBUTION_TICKERS_CONFIG.keys()) + [BENCHMARK_TICKER]
    
    ticker_monthly_prices = {}
    for ticker in all_tickers:
        print(f"Téléchargement de {ticker}...")
        daily = download_yf_history(ticker, START_DATE)
        monthly = get_monthly_prices(daily)
        ticker_monthly_prices[ticker] = monthly
        
    common_months = sorted(set.intersection(*(set(m.keys()) for m in ticker_monthly_prices.values())))
    if not common_months:
        raise RuntimeError("Aucun mois commun trouvé entre les tickers.")
        
    # common_months[0] est le mois d'initialisation (t) où l'on fixe les poids initiaux (décidés fin du mois t)
    # Les rendements commencent à partir de common_months[1] (mois t+1)
    weight_months = common_months[:-1]  # du mois 0 jusqu'à l'avant-dernier mois
    return_months = common_months[1:]  # du mois 1 jusqu' au dernier mois
    
    # 1. Génération de etf_returns.csv (date,ticker,return)
    returns_rows = []
    for month in return_months:
        prev_month = common_months[common_months.index(month) - 1]
        date_str = ticker_monthly_prices[BENCHMARK_TICKER][month][0]
        
        for ticker in all_tickers:
            p_curr = ticker_monthly_prices[ticker][month][1]
            p_prev = ticker_monthly_prices[ticker][prev_month][1]
            ret = (p_curr - p_prev) / p_prev
            returns_rows.append({
                "date": date_str,
                "ticker": ticker,
                "return": f"{ret:.6f}"
            })
            
    with RETURNS_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "ticker", "return"])
        writer.writeheader()
        writer.writerows(returns_rows)
    print(f"Fichier généré : {RETURNS_PATH}")

    # 2. Génération de weights.csv (date,ticker,country,weight) en décimal (somme = 1)
    # Le poids décidé à la fin du mois t (date_str de weight_months) s'applique au rendement du mois t+1.
    country_tickers = list(TICKERS_CONFIG.keys())
    n_countries = len(country_tickers)
    weight_val = 1.0 / n_countries
    
    weights_rows = []
    for weight_m in weight_months:
        date_str = ticker_monthly_prices[BENCHMARK_TICKER][weight_m][0]
        for ticker in country_tickers:
            country = TICKERS_CONFIG[ticker]
            weights_rows.append({
                "date": date_str,
                "ticker": ticker,
                "country": country,
                "weight": f"{weight_val:.8f}"
            })
            
    with WEIGHTS_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "ticker", "country", "weight"])
        writer.writeheader()
        writer.writerows(weights_rows)
    print(f"Fichier généré : {WEIGHTS_PATH}")
    universe_rows = []
    for ticker, country in TICKERS_CONFIG.items():
        universe_rows.append({"ticker": ticker, "country": country, "role": "fund"})
    for ticker, country in ATTRIBUTION_TICKERS_CONFIG.items():
        universe_rows.append({"ticker": ticker, "country": country, "role": "attribution"})
    universe_rows.append({"ticker": BENCHMARK_TICKER, "country": "Emerging Markets", "role": "benchmark"})

    universe_path = DATA_DIR / "etf_universe.csv"
    with universe_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["ticker", "country", "role"])
        writer.writeheader()
        writer.writerows(universe_rows)
    print(f"Fichier généré : {universe_path}")


if __name__ == "__main__":
    main()
