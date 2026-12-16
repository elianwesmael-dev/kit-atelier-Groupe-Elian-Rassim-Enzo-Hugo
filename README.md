# Kit de l’atelier

Kit de démarrage de l’atelier de Centrale Marseille.

**Sujet libre** : chaque équipe choisit son projet, son approche, ses outils et son interface.

Le kit est un point de départ facultatif : un jeu de données de marché avec un portefeuille fictif, une API Python qui les sert et un tableau de bord d’exemple. Vous pouvez le prolonger, le détourner ou repartir de zéro.

## Démarrer

Dans chaque groupe, une personne crée un fork pour le groupe et invite les autres membres. Clonez ce fork et ouvrez le dossier dans Orca. Utilisez Node.js 24, npm et Python 3.9 ou supérieur (commande `python3`). Le backend utilise la bibliothèque standard de Python.

```sh
npm ci
npm run dev
```

Ouvrez l’adresse locale affichée par Vite. **Investment** compare le portefeuille fictif à son indice de référence par titre, secteur et pays. **Research** permet de filtrer l’univers et d’ouvrir les fiches FMP. En local, Vite démarre avec le serveur de données et lui transmet la requête `/api/workshop.json`.

| Dossier | Rôle |
| --- | --- |
| `frontend/` | Navigation, tableau de bord, fiches émetteurs et types du JSON de l’API |
| `backend/` | API Python, validation des CSV, calcul des expositions et export JSON |
| `data/research/` | Instantané CSV et dictionnaire |

Pour lancer seulement l’API, utilisez `npm run dev:backend`, puis ouvrez `http://127.0.0.1:4178/api/workshop.json`.

## Travailler en équipe

1. Vérifiez le nom du fork avec `git remote get-url origin` et votre connexion GitHub avec `gh auth status`. Connectez-vous via `gh auth login --web --git-protocol https` si nécessaire.
2. Faites créer la première issue dans votre fork depuis Orca avec le skill `github-issues`. Si l’onglet Issues manque, le propriétaire l’active dans **Settings → General → Features**.
3. Travaillez sur une branche, relisez le diff, puis utilisez le skill `git-commit`. Ouvrez la PR vers le `main` de votre fork. Une autre personne relit et teste le changement.
4. Si vous voulez visualiser les branches dans Orca, cherchez **Git Graph** dans **Settings → Plugins**. Les deux skills de travail sont versionnés dans le dépôt. Codex et OpenCode les trouvent sous `.agents/skills/`, Claude Code sous `.claude/skills/`.

```sh
npm test
npm run build
```

## Données

Les [CSV de recherche](data/research/) sont inclus dans le clone. Ils donnent les indicateurs de synthèse des 209 émetteurs et les poids des 211 constituants du benchmark. Le fichier [positions.csv](data/research/positions.csv) contient 12 positions fictives. Le portefeuille est entièrement fictif. Le [dictionnaire](data/research/README.md) précise les colonnes, leurs unités et le traitement des données manquantes. Placez les exports dont l’usage est limité dans `data/local/`, en dehors du front public et selon les droits des sources. Gardez les clés d’API (modèles, fournisseurs de données) dans l’environnement de votre serveur ou de votre script local, jamais dans le code.

### Données d'ETF pays émergents

Le script `scripts/download_etf_data.py` (configuré via `scripts/config.py`) permet de télécharger depuis Yahoo Finance les cours journaliers ajustés des 7 ETF pays du fonds, des 4 ETF utilisés pour l'attribution et du benchmark `EEM` depuis décembre 2019. Il génère :
- `data/etf_returns.csv` : rendements mensuels (fin de mois, sans valeurs manquantes).
- `data/weights.csv` : poids du portefeuille équipondéré rééquilibré mensuellement (exprimés en format décimal, par exemple `0.1000`, dont la somme vaut exactement `1.0` à chaque date).

De plus, le fichier `data/benchmark_weights.csv` contient les poids par pays du benchmark MSCI Emerging Markets extraits des positions officielles de l'ETF iShares EEM au **11 décembre 2026** (source BlackRock / iShares). 

**Méthode d'attribution de performance (Brinson) et choix méthodologiques** :
1. **Périmètre et catégorie « Autres »** : Les pays du benchmark MSCI EM non couverts par les ETF détenus sont regroupés dans une catégorie unique « **Autres** ». Le poids de référence de « Autres » en fin de période $T$ est $b_{\text{Autres}, T} = 1 - \sum_{i \in 10 \text{ pays}} b_{i, T}$. Son rendement mensuel est déduit de la performance de l'ETF EEM :
   $$r_{\text{Autres}, t} = \frac{R_{\text{EEM}, t} - \sum_{i \in 10 \text{ pays}} b_{i, t} \cdot r_{i, t}}{b_{\text{Autres}, t}}$$
2. **Poids benchmark rétrospectifs par dérive** : Afin d'éviter les distorsions sur longue période (les poids actuels surestimant les pays ayant fortement surperformé comme Taïwan ou la Corée en début de période), les poids du benchmark pour chaque mois $t$ sont reconstitués par dérive rétroactive à partir des poids actuels $b_{i, T}$ en fonction des rendements historiques de chaque pays et de EEM, puis normalisés à $100\,\%$ à chaque date.
3. **Période d'analyse** : L'attribution est calculée sur les **12 derniers mois** pour refléter la composition récente de l'indice tout en bénéficiant de la dérive mensuelle exacte.

**Convention temporelle** : le portefeuille et ses poids décidés à la fin du mois $t$ s'appliquent au calcul du rendement du mois suivant $t+1$.

Pour relancer le téléchargement et recalculer les fichiers :
```sh
python3 scripts/download_etf_data.py
```

## Publier une démo

Sur votre fork public, le propriétaire active **Actions**, puis choisit **GitHub Actions** dans **Settings → Pages → Build and deployment → Source**. Dans **Actions → Déployer sur GitHub Pages**, lancez **Run workflow** sur `main`.

Le job publie le dossier `dist/`. Son résultat contient le lien public. Les merges suivants dans `main` redéploient le front. GitHub Pages sert des fichiers statiques. Pendant le build, le backend génère `dist/api/workshop.json` avec la même structure que l’API locale. Le front lit ce fichier dans la démo publiée. Pour la soutenance, faites tourner en local les appels qui demandent une clé. Si vous publiez un scénario préenregistré, indiquez-le dans votre interface.

## Soutenance de janvier

Présentez votre projet sur un cas concret : le problème choisi, ce que vous avez construit, comment vérifier un résultat important et quel choix a le plus compté. Pour la séance de démarrage, visez un premier parcours utilisable et une PR qui permet de reprendre le travail.

## Univers d'ETF : fonds et attribution

`data/etf_universe.csv` liste chaque ETF avec son rôle :
- `fund` : les 7 ETF détenus par le fonds (EWY, EWT, EWZ, EWW, INDA, UAE, THD), seuls utilisés pour les poids et les performances ;
- `attribution` : MCHI (Chine), KSA (Arabie saoudite), EZA (Afrique du Sud), EIDO (Indonésie), téléchargés uniquement pour l'attribution Brinson, avec un poids fonds nul ;
- `benchmark` : EEM.

Les pays du MSCI EM sans ETF sont regroupés dans « Autres » (environ 6 % de l'indice). Pour vérifier que les performances du fonds sont inchangées : `python3 -m scripts.check_factsheet`.

### Veille d'actualité

Le script `scripts/download_news.py` récupère, pour chacun des 7 pays du fonds, les titres économiques des 7 derniers jours sur Google News (flux RSS, gratuit, sans clé), puis note chaque titre avec VADER, de -1 (très négatif) à +1 (très positif). Il écrit `data/news_articles.csv` (pays, date, titre, source, lien, sentiment).

Le backend (`backend/news.py`) calcule pour chaque pays le sentiment moyen, la part de titres positifs et négatifs, et garde les 5 titres les plus récents. L'onglet « Veille d'actualité » croise ces informations avec le poids de chaque pays dans la stratégie sélectionnée, et signale le pays au sentiment négatif le plus exposé.

```sh
python3 -m pip install vaderSentiment   # une seule fois
python3 scripts/download_news.py
```

Le sentiment est un indicateur automatique et indicatif, calculé sur les titres seulement.
