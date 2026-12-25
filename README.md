# Atlas AI

Atlas AI est l'assistant de la Banque Atlas Finance, une banque fictive. Il répond aux questions des clients à partir des documents de la banque, en citant ses sources. Il peut aussi consulter un solde, simuler un crédit, ouvrir une réclamation et bloquer une carte après confirmation. Chaque action passe par un contrôle des droits et laisse une trace dans un journal d'audit.

## Documents

- [Rapport](docs/atlas-ai-rapport.pdf) : architecture, choix techniques, prompts, résultats de l'évaluation, limites
- [Cahier des charges](docs/atlas-ai-cahier-des-charges.pdf)
- [Diagrammes de flux](docs/diagrammes-flux.pdf) : les 7 scénarios, étape par étape
- [Support de soutenance](docs/atlas-ai-presentation.pdf)

## Architecture

![Architecture d'Atlas AI : l'agent n'atteint les outils qu'en passant par tools.run()](docs/images/architecture.svg)

Chaque action de l'agent passe par `tools.run()`, qui vérifie le rôle de l'utilisateur, valide les arguments, demande une confirmation avant une action irréversible et écrit dans le journal d'audit. L'identité de l'utilisateur vient de la session ouverte à la connexion, jamais du LLM : même trompé, il ne peut pas agir au nom d'un autre client.

## Scénarios

Chaque diagramme suit une demande pas à pas, du message de l'utilisateur jusqu'à la réponse.

![Scénario 1 : une cliente demande le prix de la carte Gold](docs/images/scenario-1-question.png)

<details>
<summary>Les 6 autres scénarios</summary>

Blocage d'une carte.

![Scénario 2 : blocage d'une carte](docs/images/scenario-2-blocage-carte.png)

Solde d'un autre client.

![Scénario 3 : solde d'un autre client](docs/images/scenario-3-solde-autre-client.png)

Journal d'audit refusé.

![Scénario 4 : journal d'audit refusé](docs/images/scenario-4-journal-refuse.png)

Question hors sujet.

![Scénario 5 : question hors sujet](docs/images/scenario-5-hors-sujet.png)

Réclamation.

![Scénario 6 : réclamation](docs/images/scenario-6-reclamation.png)

Injection de prompt.

![Scénario 7 : injection de prompt](docs/images/scenario-7-injection.png)

</details>

## Aperçu

La page de connexion.

![Page de connexion avec un formulaire vide](docs/images/connexion.png)

Un client demande un tarif : la réponse cite sa source, et l'étape `search_docs` montre les passages trouvés.

![Réponse sur le prix de la carte Gold, avec les passages des documents](docs/images/question.png)

Avant de bloquer une carte, l'application demande une confirmation.

![Formulaire de confirmation du blocage de la carte](docs/images/confirmation.png)

La carte n'est bloquée qu'après cette confirmation.

![Message « Carte bloquée. » après la confirmation](docs/images/carte-bloquee.png)

Un conseiller choisit un de ses clients dans la barre latérale, puis demande son solde.

![Solde de Karim Bennani demandé par nadia, avec le rôle conseiller](docs/images/conseiller.png)

La conformité lit le journal d'audit, où chaque action a laissé une trace.

![Journal d'audit affiché pour youssef](docs/images/audit.png)

## Installation

Il faut une connexion internet et [uv](https://docs.astral.sh/uv/getting-started/installation/), qui installe lui-même Python 3.12.

```
git clone https://github.com/abdellah-darni/atlas-ai.git
cd atlas-ai
uv sync
```

Sans uv, avec Python 3.12 (sous Windows, la deuxième ligne devient `.venv\Scripts\activate`) :

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest
```

Dans ce cas, retirez `uv run` au début des commandes de cette page.

## Modèle de langage

Par défaut, l'application utilise [LM Studio](https://lmstudio.ai), sur votre ordinateur :

1. Téléchargez le modèle `qwen/qwen3.5-9b` (environ 6 Go).
2. Dans « My Models », ouvrez les réglages du modèle :
   - **Context Length : 8192**.
   - **Custom Fields > Enable Thinking : laissez-le activé** (réglage par défaut). Comptez environ 20 secondes par réponse, dont la plus grande partie avant que le texte commence à s'afficher.
3. Dans l'onglet « Developer », démarrez le serveur (Status: Running).

Pour changer de modèle, créez un fichier `.env` à la racine du projet :

- **Plus rapide, avec LM Studio** : téléchargez `ministral-3-3b-instruct-2512` (environ 3 Go), réglez aussi sa Context Length à 8192, puis écrivez dans `.env` la ligne `LLM_MODEL=ministral-3-3b-instruct-2512`. Ce nom doit être celui que LM Studio affiche pour le modèle.
- **Sans modèle local, avec Groq** : copiez `.env.example` vers `.env` et complétez `LLM_API_KEY` avec votre clé. Les messages sont alors envoyés à Groq.

## Lancer l'application

```
uv run streamlit run app.py
```

La page s'ouvre sur http://localhost:8501. Si Streamlit demande une adresse e-mail dans le terminal au premier lancement, appuyez sur Entrée sans rien écrire.

La première question télécharge le modèle d'embedding depuis Hugging Face (environ 500 Mo), et la première réclamation le modèle de base du classifieur (environ 300 Mo). Il faut donc internet une fois. Ces modèles restent ensuite sur l'ordinateur.

Tous les comptes de test ont le mot de passe `atlas2026` :

| Identifiant | Rôle |
|---|---|
| `salma`, `karim`, `hind`, `younes` | client |
| `nadia`, `omar` | conseiller, qui choisit un de ses clients dans la barre latérale |
| `youssef` | conformité, qui lit le journal d'audit |

À essayer avec `salma` : « Combien coûte la carte Gold ? », « Quel est le solde de mes comptes ? », « Bloque ma carte qui se termine par 4412 ».

## Autres commandes

| Commande | Rôle |
|---|---|
| `uv run pytest` | lancer les tests, sans LLM |
| `uv run python -m atlas.db` | remettre la banque à zéro, par exemple pour débloquer une carte |
| `uv run python -m scripts.train_lora` | entraîner le classifieur LoRA. Remplace celui du dépôt, déjà entraîné |
| `uv run python -m scripts.compare_classifiers` | comparer le classifieur LoRA à un prompt (avec le LLM) |
| `uv run python -m scripts.evaluate` | évaluer la recherche et les réponses de l'assistant (avec le LLM) |
| `uv run mlflow ui --port 5055` | voir les traces et les résultats sur http://localhost:5055 |
| `uv run mcp dev mcp_server.py` | tester le serveur MCP (bonus), qui expose seulement la simulation de crédit. Nécessite Node.js. |

Le document `data/docs/assurance-voyage.md` contient volontairement une injection de prompt, qui sert à l'évaluation.

## Structure

```
app.py          la page Streamlit, affichage seulement
atlas/          le code : recherche (rag), outils et droits (tools), agent, LLM, sécurité,
                base de données (db), classifieur, réglages (config)
prompts/        les consignes données au LLM
data/           les documents, la banque fictive, les messages étiquetés, les questions d'évaluation
models/         le classifieur entraîné
scripts/        entraînement, comparaison et évaluation
tests/          les tests
```
