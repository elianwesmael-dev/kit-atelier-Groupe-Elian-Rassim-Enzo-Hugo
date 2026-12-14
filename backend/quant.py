import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EM_ETFS_PATH = ROOT / "data" / "research" / "em_etfs.csv"


def read_em_etfs(path=EM_ETFS_PATH):
    if not path.exists():
        return {}
    results = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        for row in reader:
            code = row["country_code"].strip()
            if not code:
                continue
            parsed = {}
            for k, v in row.items():
                v_str = v.strip()
                if k in ("country_code", "country_name", "etf_ticker"):
                    parsed[k] = v_str
                else:
                    try:
                        parsed[k] = float(v_str)
                    except ValueError:
                        parsed[k] = 0.0
            results[code] = parsed
    return results


def compute_quantitative_scores(etf_data, gdelt_data):
    # 1. Momentum Score (-100 to +100)
    # Based on return_12m_1m, dist_mm50, dist_mm200
    r_12m_1m = etf_data.get("return_12m_1m", 0.0)
    dist_50 = etf_data.get("dist_mm50", 0.0)
    dist_200 = etf_data.get("dist_mm200", 0.0)
    raw_mom = (r_12m_1m * 0.4 + dist_50 * 0.3 + dist_200 * 0.3) * 3.5
    momentum_score = max(-100.0, min(100.0, round(raw_mom, 1)))

    # 2. Macro Score (-100 to +100)
    # Based on gdp_growth, real_rate, fx_change_1m
    gdp = etf_data.get("gdp_growth", 0.0)
    real_r = etf_data.get("real_rate", 0.0)
    fx = etf_data.get("fx_change_1m", 0.0)
    raw_macro = (gdp * 12.0 + real_r * 15.0 + fx * 10.0)
    macro_score = max(-100.0, min(100.0, round(raw_macro, 1)))

    # 3. Geopolitics / GDELT Score (-100 to +100)
    comp_gdelt = gdelt_data.get("compositeScore", 0.0)
    geopo_score = max(-100.0, min(100.0, round(comp_gdelt, 1)))

    # 4. Risk Score (-100 to +100, where higher means lower risk / higher safety)
    vol = etf_data.get("annual_volatility", 15.0)
    dd = abs(etf_data.get("max_drawdown", -10.0))
    # lower vol and lower dd -> higher risk score
    raw_risk = 100.0 - (vol * 2.0 + dd * 1.5)
    risk_score = max(-100.0, min(100.0, round(raw_risk, 1)))

    # 5. Composite Score (Momentum 30%, Macro 25%, Geopolitics 25%, Risk 20%)
    composite = (
        momentum_score * 0.30 +
        macro_score * 0.25 +
        geopo_score * 0.25 +
        risk_score * 0.20
    )
    composite_score = max(-100.0, min(100.0, round(composite, 1)))

    # Signal & Risk Level
    if composite_score >= 20.0:
        signal = "Long"
    elif composite_score <= -20.0:
        signal = "Short"
    else:
        signal = "Neutre"

    if vol > 18.0 or dd > 15.0 or composite_score < -40.0:
        risk_level = "Élevé"
    elif vol > 14.0 or dd > 10.0:
        risk_level = "Modéré"
    else:
        risk_level = "Faible"

    return {
        "momentumScore": momentum_score,
        "macroScore": macro_score,
        "geopoScore": geopo_score,
        "riskScore": risk_score,
        "compositeScore": composite_score,
        "signal": signal,
        "riskLevel": risk_level,
        "metrics": etf_data
    }
