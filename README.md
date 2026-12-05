# Bug Predictor — Mini-Projet Génie Logiciel & IA

**Établissement :** Faculté des Sciences Semlalia — Université Cadi Ayyad (Master IA)  
**Module :** Génie Logiciel (Pr. Soukaina Mjahed)

## 1. Objectif du projet
**Bug Predictor** estime automatiquement le risque de bug dans les fichiers Python d'un projet logiciel à partir de :
1. **Code source collé** sur l'interface web ;
2. **Fichier Python (`.py`) téléversé** ;
3. **Historique complet d'un dépôt Git** (local ou distant), avec classement des fichiers les plus à risque.

## 2. Architecture logicielle & Design Patterns
Le projet applique les principes **POO**, **Clean Code / SOLID** et trois **Design Patterns** :
- **Stratégie (`core/strategies.py`)** : permet d'interchanger `RandomForest`, `LogisticRegression` et `GradientBoosting`.
- **Builder (`core/builder.py`)** : construit étape par étape le pipeline dataset → entraînement → évaluation → sauvegarde.
- **Singleton (`core/singleton.py`)** : garantit un chargement unique et *thread-safe* du modèle ML côté API.

```text
bug_predictor/
├── .github/workflows/ci.yml   # Pipeline CI (Flake8 + Pytest)
├── app/                       # API FastAPI & Interface Web HTML/CSS/JS
├── core/                      # Entités POO, Modèle, Stratégie, Builder, Singleton
├── models/                    # Modèle sérialisé (.joblib) et rapport d'évaluation
├── pipeline/                  # Entraînement, évaluation et prédiction
├── tests/                     # Tests unitaires et d'intégration Pytest
└── utils/                     # Extracteur AST/Radon, analyseur Git, échantillonneur Defectors
```

## 3. Installation et lancement

```bash
# Python 3.11 recommandé
# 1. Créer et activer l'environnement virtuel
python -m venv .venv
source .venv/bin/activate        # Linux / macOS / WSL
# .venv\Scripts\activate       # Windows PowerShell

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Entraîner et comparer les modèles ML
python -m pipeline.trainer

# 4. Lancer les tests automatisés
pytest -v

# 5. Démarrer l'application Web + API
uvicorn app.api:app --reload
```

Accès à l'interface : `http://127.0.0.1:8000`  
Documentation Swagger automatique : `http://127.0.0.1:8000/docs`

## 4. Utilisation avec le dataset Defectors (Zenodo 7708984)
Pour générer un échantillon stratifié depuis l'archive `defectors.zip` extraite en local :

```bash
python -m utils.defectors_sampler --source /chemin/vers/defectors/time --output data/processed/defectors_time_sample.csv --max-per-split 1500
python -m pipeline.trainer --dataset data/processed/defectors_time_sample.csv
```

## 5. Méthode et limites
- **Données par défaut :** `defectors_time_sample.csv` (échantillon Defectors).
- **Variables du modèle :** 8 métriques statiques du code. Les métriques Git sont affichées et servent à départager les ex æquo, mais ne sont pas des entrées du modèle : dans l'échantillon, elles étaient calculées à partir des lignes à prédire (fuite de données).
- **Évaluation :** découpage aléatoire stratifié ; choix du modèle par validation croisée (balanced accuracy) ; comparaison à une baseline « classe majoritaire ».
- **Limite :** le CSV ne conserve ni le dépôt ni le fichier d'origine. Des versions proches d'un même fichier peuvent se trouver à la fois en entraînement et en test : les scores sont probablement optimistes.
- **Deux résultats distincts :** le score ML repose sur les métriques ; le diagnostic vient de règles AST écrites à la main. Ils peuvent diverger.
- `utils/sample_generator.py` produit des données **synthétiques**, utilisées uniquement par les tests.
