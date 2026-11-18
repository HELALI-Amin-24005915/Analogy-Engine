# Essai réel d'un modèle local — 18 novembre 2026

## Résultat

Le diagnostic de connexion puis la chaîne Scout → Matcher → contrôles → Architect
ont fonctionné sur CPU via llama.cpp, sans clé API ni service IA distant.
L'analyse complète a pris 29,65 secondes, hors téléchargement et chargement.
Le modèle a produit 3 nœuds source et 6 nœuds cible, mais aucun mapping
exploitable. Le verdict final est rejeté et aucune proposition expérimentale
n'est acceptée. Ce résultat démontre le transport et l'exécution locale, pas une
capacité de découverte scientifique ni une performance représentative.

## Configuration observée

- Runtime officiel llama.cpp, build `b12521`, serveur lié à `127.0.0.1:18089`.
- Modèle officiel Qwen2.5-0.5B-Instruct, GGUF Q4_K_M, 491 400 032 octets.
- CPU, 4 threads, contexte 8192, une séquence, plafond serveur 1600 tokens générés.
- Température de requête 0 ; timeout client 90 secondes.
- Alias API `qwen-local-validation`, protocole compatible OpenAI, clé facultative.
- Entrées : transport hydraulique en régime de Poiseuille et résistance ohmique
  à température constante. Les textes exacts figurent dans le dossier JSON.

Empreintes SHA-256 des téléchargements :

- Runtime : `ab8343cb39e17a18f183ce0a35543a6c3dcc15fb287f55909dd182cb975e345e`,
  identique au digest de l'asset publié par GitHub.
- Modèle : `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`,
  calculé après téléchargement ; ce digest n'a pas été comparé à une empreinte indépendante.

Le runtime et le modèle ont été téléchargés dans `/tmp/analogy-local-validation`.
Aucun service système ni démarrage automatique n'a été installé. Le serveur de
validation a été arrêté après l'essai. Les fichiers temporaires peuvent être
supprimés par le système ; ils ne font pas partie des dépendances du projet.

## Artefact et vérification

[Rapport de l'essai](local-qwen-research-record.json) : dossier JSON exporté avec
les graphes et le rejet effectif. La provenance (nom du modèle, versions et
prompts système connus lors de cet essai) a été ajoutée lors de l'archivage.
L'historique brut des messages est temporaire, hors du dépôt.

```bash
python -m scripts.verify_research_record docs/validation/local-qwen-research-record.json
```

Le vérificateur doit confirmer l'intégrité du fichier et retrouver un diagnostic
structurel invalide pour mapping vide. Un échec du candidat n'est pas masqué
par un score parfait ou une proposition d'expérience inventée.

Une seule exécution, un petit modèle et des prompts inchangés ne permettent pas
de comparer des modèles ni d'estimer leur taux de réussite. Il reste à exécuter
un corpus gelé avec un modèle plus capable et un assistant de référence à budget
comparable, puis à faire examiner les hypothèses par des spécialistes.

## Sources de téléchargement

- [Release officielle llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b12521)
- [Modèle officiel Qwen](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)
