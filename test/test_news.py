import csv
import tempfile
import unittest
from pathlib import Path

from backend.news import load_news_data, sentiment_label


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["country", "date", "title", "source", "url", "sentiment"])
        writer.writeheader()
        writer.writerows(rows)


def row(country, date, title, sentiment):
    return {"country": country, "date": date, "title": title, "source": "Reuters",
            "url": "https://news.example/" + title.replace(" ", "-"), "sentiment": sentiment}


class NewsTest(unittest.TestCase):
    def test_average_label_and_shares(self):
        # Exemple à la main : Mexique 0.6, -0.2, 0.2 -> moyenne 0.2 -> "positif"
        # 2 titres positifs sur 3 (0.6 et 0.2), 1 négatif sur 3.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "news.csv"
            write_csv(path, [
                row("Mexico", "2026-12-14", "Mexico stocks rally", "0.600"),
                row("Mexico", "2026-12-16", "Mexican peso slides", "-0.200"),
                row("Mexico", "2026-12-15", "Banxico holds rates", "0.200"),
                row("Taiwan", "2026-12-16", "Taiwan exports plunge", "-0.500"),
            ])
            data = load_news_data(path)

        self.assertTrue(data["available"])
        self.assertEqual(data["updated"], "2026-12-16")
        mexico = data["countries"][0]
        self.assertEqual(mexico["country"], "Mexico")
        self.assertAlmostEqual(mexico["sentiment"], 0.2, places=6)
        self.assertEqual(mexico["label"], "positif")
        self.assertAlmostEqual(mexico["positive_share"], 0.667, places=3)
        self.assertAlmostEqual(mexico["negative_share"], 0.333, places=3)
        # Titres triés du plus récent au plus ancien
        self.assertEqual([a["date"] for a in mexico["articles"]],
                         ["2026-12-16", "2026-12-15", "2026-12-14"])
        self.assertEqual(data["countries"][1]["label"], "négatif")

    def test_labels_thresholds(self):
        self.assertEqual(sentiment_label(0.06), "positif")
        self.assertEqual(sentiment_label(0.05), "neutre")
        self.assertEqual(sentiment_label(-0.06), "négatif")
        self.assertIsNone(sentiment_label(None))

    def test_missing_file(self):
        data = load_news_data(Path(tempfile.gettempdir()) / "fichier_inexistant_news.csv")
        self.assertFalse(data["available"])
        self.assertEqual(data["countries"], [])


if __name__ == "__main__":
    unittest.main()
