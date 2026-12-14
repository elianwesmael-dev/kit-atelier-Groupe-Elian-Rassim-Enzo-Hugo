import csv
import os
import datetime

RAW_PATH = "data/raw/EEM_holdings.csv"
WEIGHTS_PATH = "data/weights.csv"
OUTPUT_PATH = "data/benchmark_weights.csv"

# Table de correspondance des noms de pays iShares vers weights.csv si nécessaire
COUNTRY_MAPPING = {
    "Korea (South)": "South Korea",
}

def build_benchmark_weights():
    if not os.path.exists(RAW_PATH):
        raise FileNotFoundError(f"Le fichier brut {RAW_PATH} est introuvable.")

    with open(RAW_PATH, encoding="utf-8") as f:
        lines = f.readlines()

    # 1. Repérer le début du tableau (ligne commençant par Ticker,)
    start_idx = -1
    for i, line in enumerate(lines):
        if line.startswith("Ticker,"):
            start_idx = i
            break

    if start_idx == -1:
        raise ValueError("Impossible de trouver la ligne d'en-tête 'Ticker,' dans le fichier EEM_holdings.csv.")

    # Extraire et formater la date de mise à jour (ex: "Dec 11, 2026" -> "2026-12-11")
    as_of_date = "2026-12-11"
    for line in lines[:5]:
        if "Fund Holdings as of" in line:
            # La ligne peut être du type: Fund Holdings as of,"Dec 11, 2026"
            parts = line.strip().split(",")
            if len(parts) >= 2:
                # Reconstituer si séparé par une virgule au milieu des guillemets
                raw_date = ",".join(parts[1:]).strip('"').strip()
                try:
                    dt = datetime.datetime.strptime(raw_date, "%b %d, %Y")
                    as_of_date = dt.strftime("%Y-%m-%d")
                except ValueError:
                    pass

    reader = csv.reader(lines[start_idx:])
    header = next(reader)
    
    col_indices = {col.strip(): idx for idx, col in enumerate(header)}
    if "Asset Class" not in col_indices or "Location" not in col_indices or "Weight (%)" not in col_indices:
        raise ValueError("Colonnes requises (Asset Class, Location, Weight (%)) introuvables dans l'en-tête.")

    ac_idx = col_indices["Asset Class"]
    loc_idx = col_indices["Location"]
    weight_idx = col_indices["Weight (%)"]

    country_weights = {}

    # 2. Lire et agréger les poids par pays (Asset Class == Equity)
    for row in reader:
        if not row or len(row) <= max(ac_idx, loc_idx, weight_idx):
            break

        asset_class = row[ac_idx].strip()
        if asset_class != "Equity":
            continue

        location = row[loc_idx].strip()
        if not location or location == "-":
            continue

        country = COUNTRY_MAPPING.get(location, location)

        weight_str = row[weight_idx].strip()
        if weight_str == "-" or not weight_str:
            weight = 0.0
        else:
            try:
                weight = float(weight_str.replace(",", ""))
            except ValueError:
                weight = 0.0

        country_weights[country] = country_weights.get(country, 0.0) + weight

    if not country_weights:
        raise ValueError("Aucune donnée d'équité n'a été trouvée dans le fichier.")

    # 3. Filtrer les pays dont le poids est strictement nul (ex: Russian Federation)
    country_weights = {c: w for c, w in country_weights.items() if w > 0.0}

    # 4. Charger les pays attendus de data/weights.csv pour validation
    expected_countries = set()
    if os.path.exists(WEIGHTS_PATH):
        with open(WEIGHTS_PATH, encoding="utf-8") as wf:
            wreader = csv.DictReader(wf)
            for wrow in wreader:
                expected_countries.add(wrow["country"])

    missing_countries = expected_countries - set(country_weights.keys())
    if missing_countries:
        raise ValueError(f"Erreur : les pays suivants de weights.csv sont absents du benchmark iShares : {missing_countries}")

    # 5. Normaliser les poids pour que le total fasse 1.0
    total_weight = sum(country_weights.values())
    if total_weight <= 0:
        raise ValueError("La somme des poids du benchmark est nulle ou négative.")

    normalized_weights = {c: w / total_weight for c, w in country_weights.items()}

    final_sum = sum(normalized_weights.values())
    if abs(final_sum - 1.0) > 1e-5:
        raise ValueError(f"La somme normalisée des poids ({final_sum}) ne vaut pas 1.0.")

    # 6. Écrire le fichier de sortie data/benchmark_weights.csv
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8", newline="") as out_f:
        writer = csv.writer(out_f)
        writer.writerow(["as_of", "country", "weight"])
        for country in sorted(normalized_weights.keys()):
            writer.writerow([as_of_date, country, f"{normalized_weights[country]:.6f}"])

    print(f"Benchmark weights successfully built: {OUTPUT_PATH} ({len(normalized_weights)} countries)")

if __name__ == "__main__":
    build_benchmark_weights()
