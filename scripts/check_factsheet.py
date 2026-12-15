#!/usr/bin/env python3
"""
Script pour calculer la performance cumulée (janvier 2020 - novembre 2026)
pour EEM, Équipondéré, Max Sharpe LO et Max Sharpe LS, et comparer avec la factsheet.
"""

import csv
from pathlib import Path
from decimal import Decimal
from backend.performance import compute_fund_returns, cumulative_performance

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

def load_csv(path):
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def get_strategy_perf(weights_path, returns_path, benchmark=False):
    returns_rows = load_csv(returns_path)
    if benchmark:
        # Pour EEM, on calcule directement la perf cumulée de l'ETF EEM
        eem_returns = [r for r in returns_rows if r["ticker"].strip() == "EEM"]
        # Filtrer de janv 2020 à nov 2026
        eem_returns = [r for r in eem_returns if r["date"].strip() >= "2020-01-01" and r["date"].strip() <= "2026-11-30"]
        monthly = [{"date": r["date"], "return": Decimal(r["return"])} for r in eem_returns]
    else:
        weights_rows = load_csv(weights_path)
        # Association par année-mois
        # On s'assure que compute_fund_returns fait bien le lien ou on adapte si besoin
        # Les poids ont une date (ex: 2019-12-31 -> 2019-12), les rendements ont une date (ex: 2020-01-31 -> 2020-01)
        # compute_fund_returns utilise les dates triées. Si les dates des poids et retours concordent par mois suivant,
        # vérifions comment compute_fund_returns procède.
        # Dans compute_fund_returns: prev_date est recherché via l'index dans all_dates.
        # Si weights a 2019-12-31 et returns a 2020-01-31, all_dates contiendra les deux, donc prev_date de 2020-01-31 sera 2019-12-31.
        fund_monthly = compute_fund_returns(weights_rows, returns_rows)
        # Filtrer de janv 2020 à nov 2026
        monthly = [m for m in fund_monthly if m["date"] >= "2020-01-01" and m["date"] <= "2026-11-30"]
    
    cumul = cumulative_performance(monthly)
    return float(cumul)

def main():
    returns_path = DATA_DIR / "etf_returns.csv"
    
    strategies = [
        ("EEM (Benchmark)", None, True, 0.5289),
        ("Équipondéré", DATA_DIR / "weights.csv", False, 1.0034),
        ("Max Sharpe LO", DATA_DIR / "weights_max_sharpe_lo.csv", False, 0.6149),
        ("Max Sharpe LS", DATA_DIR / "weights_max_sharpe_ls.csv", False, 0.6132),
    ]
    
    print(f"{'Stratégie':<20} | {'Perf. Calculée':<15} | {'Cible Factsheet':<15} | {'Écart (pts)':<12}")
    print("-" * 70)
    
    for name, w_path, is_bm, target in strategies:
        calc = get_strategy_perf(w_path, returns_path, benchmark=is_bm)
        diff_pts = (calc - target) * 100
        print(f"{name:<20} | {calc*100:6.2f}%         | {target*100:6.2f}%         | {diff_pts:+6.2f} pts")

if __name__ == "__main__":
    main()
