# Transport v1 : cas de développement quantitatifs

Ce petit corpus public contient quatre questions originales sur des lois connues,
avec réponses de référence et sources pédagogiques. Il ne mesure pas la nouveauté
scientifique. Il n'est pas un jeu tenu à l'écart de la conception des prompts.

Les cas couvrent la proportionnalité à la tension, la longueur, et deux erreurs
de transfert de l'exposant du rayon entre un tube de Poiseuille et un fil ohmique.
La formule du tube suppose un écoulement stationnaire laminaire newtonien dans
un tube circulaire rigide ; la formule du conducteur suppose un fil uniforme,
une résistivité et une température fixées. Les cas ne concernent pas les régimes
turbulents ni les composants non ohmiques.

## Exécution

Configurer le fournisseur comme pour l'application, puis lancer un assistant de
référence. Cette commande effectue quatre requêtes et peut consommer du quota :

```bash
python -m scripts.run_benchmark --output /tmp/predictions.json
python -m scripts.score_benchmark /tmp/predictions.json
```

Les réponses attendues et leurs justifications ne sont pas envoyées au modèle.
Chaque requête est indépendante, température 0, maximum 512 tokens, timeout 90 s.
Un fichier annexe conserve le prompt, l'empreinte du corpus, les réponses brutes,
les états de parsing et les durées. Les messages bruts d'erreur fournisseur et
les paramètres de connexion ne sont pas archivés. Choisir un chemin de sortie
neuf : les résultats existants ne sont pas écrasés.

Le correcteur exige un ratio numérique fini, un booléen et le bon identifiant.
Il compare le ratio avec une tolérance relative de 1e-6 et absolue de 1e-9.
Un cas n'est correct que si le nombre et la décision de transfert sont corrects.
Réponses manquantes ou invalides : échec, sans réduire le dénominateur.
Les réponses dupliquées ou portant sur des cas inconnus sont refusées.
Les explications nécessitent un examen humain ; elles ne sont pas notées par LLM.

## Premier résultat observé

Qwen2.5-0.5B-Instruct Q4_K_M a été exécuté sur CPU avec le runtime décrit dans
[le rapport local](../docs/validation/LOCAL_MODEL_RUN.md). Trois exécutions de
mise au point sont conservées dans `docs/validation/transport-baseline*` :
la première a produit zéro réponse au format, la seconde une, la troisième une.
Les deux premières précèdent l'ajout d'archivage des réponses brutes.

L'exécution tracée a obtenu **0/4** selon le correcteur. Trois réponses étaient
invalides (notamment identifiants absents et ratios sous forme de chaînes) ; la
réponse correctement structurée donnait 1,25 au lieu de 4 et acceptait à tort le
transfert du quatrième exposant. Le résultat est un constat sur cet essai et ce
modèle, pas une estimation générale de sa capacité.

Le corpus, les prompts et le collecteur ont été développés ici : il faut encore
une validation indépendante du corpus, un jeu tenu à l'écart, des répétitions
préenregistrées et un comparatif moteur/assistant avec budget mesuré comparable.
Aucun gain du moteur sur l'assistant seul n'est établi par ces fichiers.

## Sources des réponses de référence

- [Loi de Poiseuille, OpenStax](https://openstax.org/books/college-physics-2e/pages/12-4-viscosity-and-laminar-flow-poiseuilles-law)
- [Résistivité et géométrie, OpenStax](https://openstax.org/books/university-physics-volume-2/pages/9-3-resistivity-and-resistance)
- [Loi d'Ohm, OpenStax](https://openstax.org/books/university-physics-volume-2/pages/9-4-ohms-law)
