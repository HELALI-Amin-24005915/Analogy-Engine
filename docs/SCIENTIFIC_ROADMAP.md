# Analogy-Engine : trajectoire scientifique

Évaluation du code et recherche documentaire : 18 novembre 2026.

## Avis

Le potentiel distinctif est le transfert de mécanismes entre disciplines. La valeur
à démontrer : aider un chercheur à trouver une hypothèse utile, réfutable et étayée
plus rapidement qu'avec un assistant généraliste. Une révolution scientifique ne
peut pas être garantie par une architecture multi-agents.

Le dépôt est Python/Streamlit/AutoGen, et non InvoiceFlow/Astro. Aucune migration
TypeScript ni configuration Cloudflare factice n'est introduite : séparer plus tard
une interface Astro d'un service de calcul Python exige une décision d'architecture.
Ruff, MyPy strict, pré-commit et CI existent déjà. La CI doit aussi exécuter pytest.

## Constats vérifiés dans le code

- `main.run_pipeline` compare le même graphe avec lui-même : ne démontre pas un
  transfert interdisciplinaire. Demander deux domaines ou rechercher un domaine source.
- `agents/matcher.py` exige des correspondances d'arêtes vides : la préservation
  réelle des relations n'est donc pas établie par ces correspondances.
- Le Critic reçoit le mapping, sans les graphes originaux : il ne peut pas vérifier
  les identifiants ou les types contre la source. Les types déclarés par le modèle
  ne constituent pas une preuve indépendante.
- Le score du modèle est une autoévaluation, pas une probabilité calibrée de vérité.
- `app.collect_sources` recherche des liens : cela ne prouve pas qu'une publication
  soutient une phrase du rapport.
- `Librarian.search_analogies` parcourt tous les rapports et utilise des mots communs,
  sans recherche structurale ni classement scientifique.
- MongoDB désactivait la vérification des certificats TLS dans Librarian : cette exception a été retirée.

## Changements déjà réalisés

Configuration Azure conservée ; protocoles OpenAI-compatible et local ajoutés dans
la configuration et la barre latérale. Modèle libre, URL explicite, clé optionnelle
pour le local. Cache AutoGen désactivé pour les nouvelles configurations saisies.
Le Critic rejette désormais une réponse impossible à parser au lieu de l'accepter.

Cela n'est pas une compatibilité universelle vérifiée. Anthropic utilise désormais un adaptateur natif ; Gemini utilise le point
d'accès compatible officiel de Google. Les capacités JSON,
contexte et outils dépendent du modèle. Tests réels de connexion encore nécessaires.
Un serveur local est local à Streamlit : une application hébergée ne peut pas joindre
le localhost du navigateur de l'utilisateur.

## Priorités de construction

1. **Fiabilité des graphes.** Vérifier les identifiants uniques, les extrémités des
   arêtes, les correspondances injectives et les types à partir des graphes réels.
   Calculer la proportion de relations préservées ; rejeter les mappings vides.
2. **Preuves par affirmation.** Importer des articles avec DOI, titre, date,
   passages et provenance ; relier chaque affirmation à un passage. Distinguer
   observation, interprétation et hypothèse. Signaler les contradictions.
3. **Hypothèses testables.** Produire mécanisme, hypothèse nulle, prédiction
   mesurable, conditions de validité, contre-exemple et expérience minimale avec
   témoin. Une validation logique reste distincte d'une validation expérimentale.
4. **Reproductibilité.** Exporter un dossier contenant entrées, graphes, versions
   des prompts et modèles, paramètres, références, erreurs et résultats. Exclure
   les secrets. Garder aussi les tentatives infructueuses.
5. **Évaluation.** Constituer un corpus gelé d'analogies connues et de faux amis.
   Comparer à un seul LLM et à une recherche bibliographique, à budget comparable.
   Évaluation aveugle par spécialistes : utilité, nouveauté justifiée, fidélité des
   références, réfutabilité, temps et coût. Séparer conception et jeu de test.
6. **Connexions extensibles.** Ajouter des adaptateurs par protocole, test de
   connexion, inventaire de modèles, délais, annulation et erreurs compréhensibles.
   Tester chaque famille sur un serveur simulé puis un serveur réel disponible.
   Éviter toute promesse « n'importe quelle clé fonctionne ».

Commencer avec un domaine où une simulation simple permet de mesurer le transfert,
par exemple hydraulique/électricité. Étendre après une comparaison favorable avec
la référence de départ. Pas d'exécution arbitraire de code généré dans Streamlit.

## Sources et implications

- [Towards an AI co-scientist](https://arxiv.org/abs/2502.18864) : recherche sur la
  génération et l'amélioration d'hypothèses ; ne prouve pas l'efficacité de ce dépôt.
- [The AI Scientist](https://arxiv.org/abs/2408.06292) : chaîne de recherche incluant
  expériences et évaluation. Notre proposition : mesurer les résultats expérimentaux.
- [Hidden Pitfalls of AI Scientist Systems](https://arxiv.org/abs/2509.08713) :
  motivation pour conserver les traces et artefacts de recherche.
- [OpenAlex](https://help.openalex.org/api/) : recherche de publications structurées.
- [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) :
  vérification des métadonnées DOI ; un DOI valide ne vérifie pas une affirmation.
- [Ollama](https://github.com/ollama/ollama/blob/main/docs/api/openai-compatibility.mdx)
  et [LM Studio](https://lmstudio.ai/docs/developer) : interfaces compatibles pour
  réutiliser un client, avec des capacités qui restent propres au serveur/modèle.

## Vérification des connexions

Un bouton « Test connection » envoie une requête de chat au modèle configuré,
avec un délai de 15 secondes sans réessai automatique. Il distingue les erreurs
d'accès, de route/modèle, de quota et de réseau sans afficher le corps brut
d'une erreur fournisseur. Cette requête peut consommer du quota.

Les tests HTTP locaux vérifient le client OpenAI utilisé par le diagnostic et
le client AutoGen utilisé par les agents, avec l'URL et le nom de modèle choisis.
Ce serveur simulé prouve le transport du protocole ; il ne mesure pas les
capacités d'un modèle réel. Aucun exécutable Ollama/LM Studio n'a été trouvé
dans le PATH lors de cette vérification.

Les contrôles d'intégrité rejettent désormais les identifiants inconnus, les
identifiants dupliqués, les arêtes invalides et les mappings vides. Les verdicts
mal typés ou incomplets du Critic sont rejetés. Le pipeline Python demande
explicitement un deuxième texte de domaine. Le contrôle des relations
sémantiques préservées et l'évaluation scientifique restent à construire.

## Mesure déterministe des relations

`core/structure.py` mesure les arêtes dirigées distinctes. La couverture est le
rapport entre arêtes source dont les deux extrémités sont mappées et toutes les
arêtes source. La conservation est le rapport entre arêtes couvertes retrouvées
dans le graphe cible et toutes les arêtes couvertes. Les libellés sont comparés
après normalisation de casse et d'espaces, sans inférer de synonymes.

Une relation inversée ou de libellé différent n'est pas comptée comme conservée.
Sans arêtes éligibles, le taux reste indéfini. Les mappings non injectifs ou
invalides ne sont pas scorés. Le Matcher attache ce diagnostic au mapping pour
le Critic et la traçabilité ; l'interface recalcule les chiffres sur les graphes
stockés, y compris pour les anciens rapports. Un diagnostic structurel invalide
ne peut pas être accepté par le Critic.

Limite : ces chiffres évaluent les graphes extraits, pas la véracité des textes ni
l'équivalence physique des mécanismes. Une différence de vocabulaire peut
expliquer une faible conservation. Une forte conservation ne démontre ni
nouveauté, ni causalité, ni validité expérimentale.

## Export auditable

L'interface propose un dossier JSON versionné avec rapport, graphes et diagnostic
structurel recalculé. Les nouvelles analyses de l'interface enregistrent le modèle,
le protocole, les versions disponibles des bibliothèques et les prompts système.
Les champs libres de propriétés et les configurations de connexion ne sont pas
exportés. Le contenu scientifique peut rester confidentiel : il faut le relire
avant partage.

`python -m scripts.verify_research_record fichier.json` contrôle l'empreinte SHA-256
et recalcule le diagnostic hors ligne. Une empreinte n'est pas une signature et
ne prouve pas la provenance. Le résultat n'atteste pas la vérité scientifique.
Les anciennes analyses sans provenance restent explicitement incomplètes.
L'historique complet des réponses intermédiaires et paramètres effectifs du
fournisseur reste à ajouter pour une traçabilité de génération plus complète.

## Hypothèses et expériences proposées

Le contrat `ExperimentProposal` impose hypothèse, mécanisme proposé, hypothèse
nulle, prédiction, variables, unité de mesure, témoin, procédure, réfutation,
conditions de validité, facteurs de confusion et plan d'analyse. Le statut est
limité à `proposed`. Les champs vides et les statuts inventés sont rejetés.

L'Architect demande ce protocole sans inventer de résultats ni de nouveauté
vérifiée. Les analogies rejetées par le Critic ne reçoivent pas de proposition
acceptée. Une proposition générée mais invalide est omise et signalée, plutôt
que complétée avec des valeurs fictives. Les anciens rapports restent lisibles.

La proposition figure dans l'interface et les exports Markdown, PDF et JSON.
Ces contrôles vérifient la complétude du format, pas la pertinence scientifique
ni la sûreté d'une expérience. L'évaluation par des spécialistes et des essais
comparatifs reste nécessaire. Aucune expérience n'est exécutée automatiquement.

## Métadonnées bibliographiques

Une recherche par DOI utilise uniquement `api.crossref.org`, sans suivre les URL
fournies ni les redirections. Les métadonnées récupérées comprennent titre,
auteurs, éditeur, année disponible, DOI et date de consultation. Le DOI retourné
doit correspondre au DOI demandé. Le statut de soutien aux affirmations reste
obligatoirement `not_assessed`.

Le test réel du 18 novembre 2026 sur `10.1038/nature14539` a retrouvé « Deep
learning », LeCun, Bengio et Hinton, 2015. Les tests simulés couvrent les erreurs,
les adresses arbitraires et les réponses portant sur un autre DOI. Les références
ajoutées sont maintenant conservées en base pour les rapports enregistrés et
incluses dans les exports JSON/Markdown/PDF. Les exemples non enregistrés
conservent les ajouts uniquement dans la session.

Source de l'intégration : [documentation officielle Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/).
Une publication identifiée ne fournit pas automatiquement une preuve pour les
affirmations du rapport : il reste à relier les affirmations à des passages lus,
avec provenance et examen des contradictions ou mises à jour.

## Persistance des références

L'enregistrement initial renvoie désormais son identifiant au parcours de
génération. L'ajout de références met à jour uniquement le champ bibliographique
du rapport correspondant, à condition que sa valeur n'ait pas changé depuis la
lecture. Une suppression ou modification concurrente déclenche un message
invitant à rouvrir le rapport. Les erreurs MongoDB n'affichent pas les détails
de connexion. Les tests unitaires contrôlent les requêtes de mise à jour et
les conflits simulés ; une validation sur une base réelle reste nécessaire.

## Extension des fournisseurs

Anthropic est pris en charge par le client Messages natif du SDK et l'adaptateur
AutoGen installé. Le diagnostic et les agents ont été testés contre un serveur
HTTP local qui vérifie `/v1/messages` et le nom du modèle. Gemini dispose d'un
choix dédié utilisant l'API compatible officielle de Google, sans passerelle
tierce. Les deux acceptent un endpoint vide pour leur adresse officielle.

Les modèles restent choisis explicitement selon les droits du compte ; aucune
clé n'est devinée ou testée contre plusieurs fournisseurs. Les tests ne remplacent
pas une vérification réelle avec un compte fournisseur. Le SDK Anthropic est
ajouté aux dépendances et AutoGen est fixé à la version 0.11.0 effectivement
utilisée et vérifiée dans cet environnement.

## Parcours local sans service de base de données

Sans `MONGODB_URI`, SQLite conserve les rapports et références sur la machine
qui exécute l'application (`LOCAL_DB_PATH`). MongoDB reste utilisé s'il est
configuré ; une panne ne provoque pas un changement silencieux de base. Le
stockage actif est indiqué dans la barre latérale. Le fichier local est ignoré
par Git et doit être sauvegardé par l'utilisateur. Il ne remplace pas un stockage
persistant pour un hébergement dont le disque est éphémère.

Les tests utilisent un vrai fichier SQLite : réouverture, recherche, suppression,
ajout de références et refus d'une mise à jour concurrente périmée. Le test de
démarrage Streamlit sans MongoDB ni clé API s'est terminé sans exception.
L'exécution de modèles locaux et les recherches bibliographiques sont des
capacités distinctes ; ces dernières restent des accès réseau.

## Premier domaine d'évaluation choisi

Avec la carte blanche donnée par l'utilisateur, le premier domaine retenu est
la physique/ingénierie : transfert hydraulique-électricité. Il possède des lois
quantitatives connues et des limites qui permettent de construire de faux amis.

Cas positifs : débit proportionnel à la différence de pression en régime de
Poiseuille, courant proportionnel à la tension pour une résistance ohmique
constante. Cas négatif essentiel : ne pas transférer aveuglément la dépendance
au rayon. Dans le tube idéal, la conductance varie comme la puissance quatre du
rayon ; une analogie qualitative de transport ne justifie pas de copier cette
loi géométrique à un conducteur électrique. Les conditions physiques et les
unités doivent être examinées séparément.

Références pédagogiques consultées :
- [Poiseuille, OpenStax](https://openstax.org/books/college-physics-2e/pages/12-4-viscosity-and-laminar-flow-poiseuilles-law)
- [Loi d'Ohm, OpenStax](https://openstax.org/books/university-physics-volume-2/pages/9-4-ohms-law)

Ces cas servent à établir une référence connue, pas à revendiquer une découverte.
Il reste à constituer un jeu de cas gelé, mesurer les réponses de vrais modèles
et comparer le moteur à un assistant seul à budget identique.

## Intégration des agents

Un test parcourt les vrais clients et parseurs Scout → Matcher → Critic →
Architect sur un serveur HTTP déterministe. Il vérifie deux extractions de
domaines distincts, le passage des résultats, puis l'export et la recomputation
hors ligne du rapport. Le pipeline Python conserve maintenant les graphes et le
verdict réellement utilisés ; son contrôle intègre les correspondances injectives.
Ce test valide l'orchestration et le transport, pas les capacités d'un modèle.

Les sondes locales sur les ports courants Ollama (11434) et LM Studio (1234) n'ont
trouvé aucun serveur accessible. Aucun moteur torch/transformers/llama_cpp n'est
installé dans l'environnement Python inspecté. L'essai sur un modèle local réel
reste donc distinct des tests HTTP simulés.

## Validation réelle d'un modèle local

La vérification locale manquante a été effectuée avec llama.cpp `b12521` et
Qwen2.5-0.5B-Instruct Q4_K_M sur CPU, sans clé. Le diagnostic de connexion et la
chaîne complète fonctionnent. L'analyse a cependant produit un mapping vide,
correctement rejeté, sans expérience acceptée. Détails et dossier JSON :
[essai local réel](validation/LOCAL_MODEL_RUN.md).

Ce résultat change la prochaine étape : il faut comparer un modèle plus capable
et une référence sur des cas gelés, plutôt que conclure que la compatibilité de
transport suffit à garantir la qualité scientifique. Le serveur temporaire a
été arrêté après l'essai.

## Corpus quantitatif de développement

`benchmarks/transport-v1.json` fixe quatre cas et leurs références. Le collecteur
interroge un assistant seul sans transmettre les réponses de référence. Le
correcteur vérifie les ratios et les décisions de transfert, pénalise les cas
absents et refuse les doublons. Il ne délègue pas la note au modèle.

L'essai tracé du petit Qwen local obtient 0/4, avec trois réponses non exploitables
au format et une réponse structurée physiquement incorrecte. Deux essais de
mise au point antérieurs sont aussi conservés, sans sélectionner un meilleur
résultat. Le corpus est public et utilisé pendant le développement : un jeu
indépendant et une comparaison de budgets mesurés restent nécessaires.
Voir [le protocole et les limites](../benchmarks/README.md).

## Échec explicite de l'extraction

L'essai réel a motivé un durcissement du Scout : les types d'ontologie inconnus
ou absents ne sont plus remplacés par `STRUCTURE`. Un JSON invalide, une liste
manquante, un graphe vide, des identifiants vides/dupliqués, des labels vides et
des arêtes pointant vers des concepts inexistants arrêtent l'analyse avec une
erreur explicite. La seule transformation de présentation est le formatage des
labels en PascalCase ; elle n'invente aucun type.

Le test d'intégration HTTP confirme qu'un Scout invalide ne déclenche ni seconde
extraction, ni Matcher, ni Critic, ni Architect. L'interface affiche l'erreur
d'extraction comme telle plutôt que comme un échec d'authentification. Les
exceptions fournisseur inconnues ne sont plus affichées avec leur traceback brut.
Ces contrôles portent sur la validité du contrat ; un graphe bien formé peut
toujours être une mauvaise représentation scientifique du texte.

## Revue humaine des passages associés aux affirmations

Les rapports disposent de notes bibliographiques par affirmation : texte exact
de l'affirmation, DOI déjà attaché, contexte fourni, extrait exact, localisation,
appréciation `supports` / `contradicts` / `uncertain`, date et provenance explicite
`user_supplied_not_independently_verified`. Le contrat vérifie que l'extrait est
présent dans le contexte, que l'affirmation existe et que le DOI est attaché.

L'interface expose le nombre d'affirmations ayant une revue fournie, sans le
présenter comme un taux de vérité. Les notes restent dans SQLite/MongoDB et dans
les exports. Une suppression de référence qui détacherait une note est refusée.
La concurrence sur les notes est contrôlée comme pour la bibliographie.

Limites : le passage est fourni par l'utilisateur, pas récupéré et authentifié
auprès de l'éditeur. Sa pertinence et la solidité de l'interprétation restent à
examiner. Le statut Crossref de soutien reste `not_assessed` ; aucune publication
ne devient une validation automatique. Les tests couvrent liens invalides,
extraits inventés, contradictions, persistance SQLite et export du contexte.

## Cohérence des images entre rapports

Le fichier partagé `last_analogy_graph.png` pouvait faire apparaître une image
sans rapport avec l'analyse ouverte, notamment pour les anciens rapports sans
trace. Le web n'utilise plus ce fichier : la carte est rendue en mémoire depuis
les graphes du rapport courant et chaque figure possède son propre état.

Les tests vérifient le cas sans trace, un graphe aux extrémités inventées, la
correspondance de l'image Markdown, la présence/absence d'image PDF et deux
rendus simultanés. Les libellés des relations sont affichés ; un PNG séparé est
téléchargeable. Le Markdown utilise une image intégrée en data URL, que certains
hébergeurs peuvent bloquer. Le PDF embarque l'image du rapport courant.

Les fichiers historiques préexistants ne sont pas supprimés ou modifiés par
cette correction. L'export explicite de fichier reste disponible pour la CLI.

## Recherche structurelle dans les rapports enregistrés

La vue d'un rapport permet maintenant de retrouver des traces enregistrées sur
la base de relations dirigées typées, profils de degrés des nœuds et chemins de
longueur deux. Les noms et identifiants des concepts ne participent pas au score.
Le score est le Jaccard des multiensembles de caractéristiques ; chaque rapport
contribue sa meilleure trace et le rapport courant est exclu.

L'affichage conserve le verdict antérieur, y compris les candidats rejetés, et
permet d'ouvrir directement un résultat. Les graphes sans relations ou invalides
ne reçoivent pas de score parfait. Les tests comparent un changement de vocabulaire,
une relation opposée, une chaîne et un embranchement, le choix de la meilleure
trace et l'exclusion du rapport courant.

Limites : les relations sont comparées littéralement après normalisation de casse
et d'espaces ; les synonymes ne sont pas inférés. Des graphes différents peuvent
partager ces caractéristiques. Ce n'est pas une preuve d'isomorphisme ni de
validité scientifique. Le classement dépend de la qualité des extractions et
parcourt les rapports déjà chargés ; un index persistant reste à construire.
L'ancienne recherche textuelle de la CLI reste distincte de cette nouvelle vue.
