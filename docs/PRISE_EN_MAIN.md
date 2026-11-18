# Tester Analogy-Engine soi-même

## Lancer l'application

Depuis le dossier du projet :

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
MONGODB_URI="" python -m streamlit run app.py
```

Ouvrir l'adresse affichée dans le terminal, généralement `http://localhost:8501`.
`MONGODB_URI=""` choisit le stockage SQLite local, sans modifier votre `.env`.
Si l'environnement virtuel n'existe pas, le créer avant les commandes précédentes :

```bash
python3 -m venv .venv
```

## Choisir un modèle

Dans la barre latérale :

- **openai** : clé, modèle et adresse compatible, par exemple `https://api.openai.com/v1`.
- **anthropic** : clé et nom exact du modèle accessible ; endpoint vide pour l'API officielle.
- **gemini** : clé et modèle accessible ; endpoint vide pour l'adresse officielle compatible.
- **azure** : clé, endpoint de la ressource et nom du déploiement.
- **local** : modèle installé et serveur lancé par vos soins. Ollama utilise
  généralement `http://localhost:11434/v1`, LM Studio l'adresse de son panneau serveur.
  La clé peut rester vide si le serveur n'en demande pas.

Le serveur temporaire utilisé pendant le développement a été arrêté. Aucun modèle
local n'est lancé automatiquement. `localhost` désigne la machine qui exécute Streamlit.
Une clé doit correspondre au protocole choisi ; toutes les API du marché ne sont
pas compatibles et une clé seule ne permet pas de deviner leur fonctionnement.

Cliquer sur **Test connection** : une petite requête est envoyée au modèle et peut
consommer du quota. En cas de succès, passer à **Dual Domain**.

## Premier essai manuel

Source :

> Dans un tube rigide avec écoulement laminaire stationnaire d'un fluide newtonien,
> la différence de pression entraîne le débit. À géométrie et viscosité constantes,
> le débit vaut la différence de pression divisée par la résistance hydraulique.

Cible :

> Dans une résistance électrique ohmique à température constante, la tension
> entraîne le courant. À résistance constante, le courant vaut la tension divisée
> par la résistance électrique.

Lancer l'analyse. Vérifier les concepts, les relations, le verdict du Critic et les
limites de l'analogie. Un rejet ou une erreur d'extraction peut être un résultat
normal, surtout avec un petit modèle. Le score n'est pas une probabilité de vérité.
Une proposition d'expérience n'est ni une expérience réalisée ni un résultat établi.

## Vérifier la conservation et les exports

1. Rouvrir le rapport depuis **Knowledge Base**.
2. Télécharger le graphe PNG, le PDF, le Markdown ou le dossier JSON lorsque disponible.
3. Ajouter un DOI via **Publication metadata by DOI**. Cela vérifie les métadonnées,
   sans prouver que la publication soutient une affirmation.
4. Pour relier une affirmation à un passage lu, utiliser **Review evidence for findings**.
   Les avis « supports », « contradicts » et « uncertain » restent des appréciations humaines.
5. Après plusieurs rapports, essayer **Find similar mechanisms in saved reports**.

Le fichier SQLite se trouve par défaut dans `data/analogy-engine.sqlite3`.
Il reste sur cette machine et n'est pas envoyé sur GitHub. Sauvegardez-le si nécessaire.

## Arrêter

Dans le terminal de Streamlit : `Ctrl+C`.
Arrêter séparément votre serveur local si vous en avez lancé un.
