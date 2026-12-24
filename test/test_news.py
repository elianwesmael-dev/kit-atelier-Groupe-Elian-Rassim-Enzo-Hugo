import csv
import tempfile
import unittest
from pathlib import Path

from backend.news import balance_label, load_news_data
from scripts.download_news import assign_to_main_country, drop_near_duplicates, economic_rule, is_noise, update_history

ARTICLE_FIELDS = ["country", "date", "title", "source", "url", "sentiment", "label"]
HISTORY_FIELDS = ["run_date", "country", "count", "sentiment", "balance", "model"]


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def article(country, day, title, sentiment, label):
    return {"country": country, "date": day, "title": title, "source": "Reuters",
            "url": "https://news.example/" + title.replace(" ", "-"),
            "sentiment": sentiment, "label": label}


class NewsBackendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.articles = Path(self.tmp.name) / "news.csv"
        self.history = Path(self.tmp.name) / "history.csv"
        # Exemple à la main, Mexique : 1 positif, 1 neutre, 2 négatifs sur 4
        # -> solde = (1 - 2) / 4 = -25 % -> "négatif"
        write_csv(self.articles, ARTICLE_FIELDS, [
            article("Mexico", "2026-12-15", "Mexico stocks rally", "0.800", "positif"),
            article("Mexico", "2026-12-16", "Mexican peso slides", "-0.600", "négatif"),
            article("Mexico", "2026-12-14", "Banxico meets", "0.000", "neutre"),
            article("Mexico", "2026-12-17", "Mexico exports fall", "-0.400", "négatif"),
            article("Taiwan", "2026-12-17", "Taiwan stocks rise", "0.700", "positif"),
        ])
        # Historique : il y a 7 jours le solde du Mexique était +5 %,
        # hier (trop récent pour comparer) +50 %. Taïwan : pas d'ancien relevé.
        write_csv(self.history, HISTORY_FIELDS, [
            {"run_date": "2026-12-11", "country": "Mexico", "count": 20, "sentiment": "0.1",
             "balance": "0.050", "model": "FinBERT"},
            {"run_date": "2026-12-17", "country": "Mexico", "count": 20, "sentiment": "0.4",
             "balance": "0.500", "model": "FinBERT"},
            {"run_date": "2026-12-18", "country": "Taiwan", "count": 1, "sentiment": "0.7",
             "balance": "1.000", "model": "FinBERT"},
        ])

    def tearDown(self):
        self.tmp.cleanup()

    def test_balance_label_and_counts(self):
        data = load_news_data(self.articles, self.history)
        mexico = data["countries"][0]
        self.assertEqual(data["model"], "FinBERT")
        self.assertEqual((mexico["positive_count"], mexico["negative_count"], mexico["count"]), (1, 2, 4))
        self.assertAlmostEqual(mexico["balance"], -0.25, places=6)
        self.assertEqual(mexico["label"], "négatif")
        self.assertAlmostEqual(mexico["sentiment"], -0.05, places=6)
        self.assertEqual([a["date"] for a in mexico["articles"]],
                         ["2026-12-17", "2026-12-16", "2026-12-15", "2026-12-14"])

    def test_trend_against_relevé_of_at_least_5_days(self):
        # Dernier relevé : 2026-12-18 -> on compare au relevé du 2026-12-11 (+5 %), pas à celui du 17.
        data = load_news_data(self.articles, self.history)
        mexico, taiwan = data["countries"]
        self.assertAlmostEqual(mexico["previous_balance"], 0.05, places=6)
        self.assertAlmostEqual(mexico["trend_delta"], -0.30, places=6)
        self.assertEqual(mexico["trend"], "down")
        self.assertIsNone(taiwan["trend"])

    def test_thresholds_and_missing_file(self):
        self.assertEqual(balance_label(0.11), "positif")
        self.assertEqual(balance_label(0.10), "neutre")
        self.assertEqual(balance_label(-0.11), "négatif")
        data = load_news_data(Path(self.tmp.name) / "absent.csv", Path(self.tmp.name) / "absent2.csv")
        self.assertFalse(data["available"])


class NewsScriptTest(unittest.TestCase):
    def test_title_goes_to_first_country_cited(self):
        shared = {"date": "2026-12-16", "title": "Mexico's ties with Brazil won't replace US trade",
                  "source": "Reuters", "url": "u"}
        brazil_only = {"date": "2026-12-16", "title": "Brazil inflation eases",
                       "source": "Reuters", "url": "v"}
        result = assign_to_main_country({"Brazil": [shared, brazil_only], "Mexico": [shared]})
        self.assertEqual([a["title"] for a in result["Mexico"]], [shared["title"]])
        self.assertEqual([a["title"] for a in result["Brazil"]], ["Brazil inflation eases"])

    def test_near_duplicates_and_source_cap(self):
        def a(title, source):
            return {"title": title, "source": source}
        articles = [
            a("Seoul stocks open higher on eased US-China trade tensions", "Herald"),
            a("Seoul stocks open higher on eased U.S.-China trade tensions", "Yonhap"),
            a("(2nd LD) Seoul stocks open higher on eased US-China trade tensions", "Yonhap"),
            a("Korea exports rise", "Yonhap"),
            a("Korea inflation slows", "Yonhap"),
            a("Korean won gains", "Yonhap"),
            a("Samsung unveils new chip", "Yonhap"),
        ]
        kept = [k["title"] for k in drop_near_duplicates(articles)]
        # Les 2 copies du 1er titre sortent, puis Yonhap est limité à 3 titres.
        self.assertEqual(kept, ["Seoul stocks open higher on eased US-China trade tensions",
                                "Korea exports rise", "Korea inflation slows", "Korean won gains"])

    def test_economic_rule(self):
        def label(title):
            return economic_rule(title, 0.9, "positif")[1]
        self.assertEqual(label("Mexican inflation hits highest point in two years"), "négatif")
        self.assertEqual(label("Inflation accelerates in Brazil and Mexico"), "négatif")
        self.assertEqual(economic_rule("India inflation eases in November", 0.0, "neutre")[1], "positif")
        self.assertEqual(label("Brazil Inflation Breaches 5% Despite Hefty Borrowing Costs"), "négatif")
        # Sans indicateur concerné, l'avis de FinBERT est conservé.
        self.assertEqual(label("Taiwan stocks surge to record high"), "positif")

    def test_noise_filter(self):
        self.assertTrue(is_noise("Thailand vs Uzbekistan Cricket Prediction Market"))
        self.assertTrue(is_noise("Empress of Flames boosts Thailand's economy, Netflix says"))
        self.assertFalse(is_noise("Thai baht weakens as exports slow"))

    def test_history_same_day_replaced(self):
        old = [{"run_date": "2026-12-18", "country": "Taiwan", "balance": "0.1"},
               {"run_date": "2026-12-11", "country": "Taiwan", "balance": "0.3"}]
        new = [{"run_date": "2026-12-18", "country": "Taiwan", "balance": "0.2"}]
        merged = update_history(old, new)
        self.assertEqual([(r["run_date"], r["balance"]) for r in merged],
                         [("2026-12-11", "0.3"), ("2026-12-18", "0.2")])


if __name__ == "__main__":
    unittest.main()
