# Script de démo vidéo — Analogy-Engine

**Durée estimée :** 8–12 minutes
**À suivre à la lettre pour la démo.**

---

## PARTIE 1 — Introduction (30 s)

### FR
> « Bonjour, je vous présente **Analogy-Engine**, un moteur d’analogies scientifiques propulsé par l’IA. Il relie des domaines éloignés — comme l’hydraulique et l’électricité, ou les écosystèmes et les microservices — via une chaîne d’agents spécialisés, et génère des rapports structurés avec un plan d’action technique. »

### EN
> "Hello, I'm presenting **Analogy-Engine**, an AI-powered scientific analogy engine. It connects distant domains—such as hydraulics and electricity, or ecosystems and microservices—through a chain of specialized agents, and generates structured reports with a technical action plan."

---

## PARTIE 2 — Présentation des deux modes d’utilisation (1 min)

### FR
> « L’application fonctionne en **deux modes** :
>
> 1. **Mode Démo** — Par défaut, sans clé API. Vous pouvez parcourir des exemples pré-générés dans la base de connaissances.
> 2. **Mode Live** — Avec vos identifiants Azure OpenAI dans la barre latérale, vous débloquez la génération en temps réel : le mode **Dual Domain** et le mode **Researcher**. »

### EN
> "The application runs in **two modes**:
>
> 1. **Demo Mode** — Default, no API key required. You can browse pre-generated examples in the knowledge base.
> 2. **Live Mode** — With your Azure OpenAI credentials in the sidebar, you unlock real-time generation: **Dual Domain** mode and **Researcher** mode."

---

## PARTIE 3 — Mode Démo (1 min 30 s)

### Actions à faire
1. Lancer l’app : `streamlit run app.py`
2. Ne pas entrer de clé API
3. Montrer l’écran d’accueil : message « Demo/Archive Mode »
4. Montrer les exemples pré-générés (Neural networks ↔ Memristors, Blockchain ↔ Medieval ledgers, etc.)
5. Cliquer sur « View details » pour un exemple
6. Montrer la barre latérale : Knowledge Base, nombre de rapports

### FR
> « En mode Démo, l’interface affiche des exemples d’analogies scientifiques de qualité. On peut explorer les détails : findings, recommandations, mécanismes transférables, roadmap technique. La base de connaissances liste tous les rapports disponibles. »

### EN
> "In Demo mode, the interface shows high-quality scientific analogy examples. We can explore the details: findings, recommendations, transferable mechanisms, technical roadmap. The knowledge base lists all available reports."

---

## PARTIE 4 — Passage au Mode Live (30 s)

### Actions à faire
1. Dans la barre latérale : **API Key** → entrer la clé Azure OpenAI
2. **Endpoint URL** → entrer l’URL (ex. `https://xxx.openai.azure.com/`)
3. **Deployment** → laisser « gpt-4o » (recommandé)
4. Vérifier l’apparition du message vert : « Live Mode activated »

### FR
> « Pour activer le mode Live, je saisis ma clé API et mon endpoint Azure OpenAI. Dès que les deux champs sont remplis, le mode Live s’active instantanément. »

### EN
> "To activate Live mode, I enter my API key and Azure OpenAI endpoint. As soon as both fields are filled, Live mode activates instantly."

---

## PARTIE 5 — Test 1 : Mode Dual Domain (3–4 min)

### Requête à utiliser (bien pensée pour graphes et rapport pertinents)

#### FR — Domaine source
```
Dans un circuit électrique, une haute tension crée un courant, une résistance le limite. Les interrupteurs contrôlent le flux ; les piles fournissent la tension.
```

#### FR — Domaine cible
```
Dans un système hydraulique, une haute pression crée un débit d'eau, une section étroite le restreint. Les vannes contrôlent le flux ; les pompes ajoutent la pression.
```

#### EN — Source domain
```
In an electric circuit, high voltage drives current, a resistor limits it. Switches control the flow; batteries provide voltage.
```

#### EN — Target domain
```
In a hydraulic system, high pressure creates water flow, a narrow section restricts it. Valves control the flow; pumps add pressure.
```

### Actions à faire
1. Cliquer sur « ➕ New research » dans la barre latérale
2. Onglet **Generate** → sous-onglet **Dual Domain**
3. Coller le **Source Domain** (électricité)
4. Coller le **Target Domain** (hydraulique)
5. Optionnel : cocher « Academic Papers » ou « Filter Noise » pour des sources plus pertinentes
6. Cliquer sur **Launch Analysis**
7. Montrer la console « Agent Activity Log » : Scout → Matcher → Critic → Architect
8. Attendre la fin (2–5 min)

### FR
> « En mode Dual Domain, je compare deux domaines que je définis. Ici : l’électricité en source, l’hydraulique en cible. Je lance l’analyse. Les agents Scout, Matcher, Critic et Architect travaillent en chaîne. Le Scout extrait les graphes logiques, le Matcher aligne les nœuds, le Critic valide la cohérence, l’Architect synthétise le rapport. »

### EN
> "In Dual Domain mode, I compare two domains I define. Here: electricity as source, hydraulics as target. I launch the analysis. The Scout, Matcher, Critic, and Architect agents work in sequence. The Scout extracts logical graphs, the Matcher aligns nodes, the Critic validates consistency, the Architect synthesizes the report."

---

## PARTIE 6 — Résultat Dual Domain : graphe et rapport (1 min 30 s)

### Actions à faire
1. Montrer le **graphe d’analogie** (deux graphes avec nœuds reliés par des pointillés)
2. Montrer le **Score de confiance** du Critic
3. Parcourir : Summary, Findings, Recommendation
4. Ouvrir l’expander **Engineering Action Plan** : Transferable Mechanisms, Technical Roadmap, Key Metrics, Potential Pitfalls
5. Montrer l’onglet **Sources** (liens DuckDuckGo)

### FR
> « Le rapport affiche le graphe d’analogie : les nœuds du domaine source et cible sont alignés visuellement. Le Critic donne un score de confiance. Le rapport contient un résumé, des findings, une recommandation, et un plan d’action technique avec mécanismes transférables, roadmap, métriques et pièges potentiels. Les sources sont collectées via DuckDuckGo. »

### EN
> "The report displays the analogy graph: source and target domain nodes are visually aligned. The Critic provides a confidence score. The report includes a summary, findings, a recommendation, and a technical action plan with transferable mechanisms, roadmap, metrics, and potential pitfalls. Sources are collected via DuckDuckGo."

---

## PARTIE 7 — Test 2 : Mode Researcher (3–4 min)

### Requête à utiliser (bien pensée pour découverte d’analogies)

#### FR
```
Comment transférer les principes des écosystèmes naturels (résilience, redondance, émergence) vers la conception de systèmes distribués tolérants aux pannes et auto-organisés ?
```

#### EN
```
Which principles from natural ecosystems (resilience, redundancy, emergence) can be formally transferred to the design of fault-tolerant, self-organizing distributed systems?
```

### Actions à faire
1. Cliquer sur « ➕ New research »
2. Onglet **Generate** → sous-onglet **Researcher Mode**
3. Coller la requête (FR ou EN)
4. Cliquer sur **Discover Analogies**
5. Montrer la suggestion du **Visionary** (ex. « Natural ecosystems »)
6. Attendre la fin du pipeline
7. Montrer le graphe et le rapport générés

### FR
> « En mode Researcher, je décris mon problème. L’agent Visionary propose un domaine source éloigné — ici les écosystèmes naturels. Le pipeline complet s’exécute ensuite : Scout, Matcher, Critic, Architect. On obtient une analogie entre écosystèmes et systèmes distribués, avec des mécanismes transférables comme les circuit breakers ou la redondance. »

### EN
> "In Researcher mode, I describe my problem. The Visionary agent suggests a distant source domain—here, natural ecosystems. The full pipeline then runs: Scout, Matcher, Critic, Architect. We get an analogy between ecosystems and distributed systems, with transferable mechanisms like circuit breakers or redundancy."

---

## PARTIE 8 — Export et base de connaissances (1 min)

### Actions à faire
1. Cocher « Include sources in export » si souhaité
2. Télécharger le rapport en **Markdown** (.md)
3. Télécharger le rapport en **PDF** (.pdf)
4. Montrer la barre latérale : le nouveau rapport apparaît dans la Knowledge Base
5. Cliquer sur un rapport pour le recharger

### FR
> « On peut exporter le rapport en Markdown ou en PDF. Les rapports sont stockés dans MongoDB et apparaissent dans la base de connaissances. On peut les consulter à tout moment. »

### EN
> "We can export the report as Markdown or PDF. Reports are stored in MongoDB and appear in the knowledge base. We can consult them at any time."

---

## PARTIE 9 — Conclusion (30 s)

### FR
> « Analogy-Engine : mode Démo pour explorer sans configuration, mode Live pour générer des analogies en temps réel. Dual Domain pour comparer deux domaines, Researcher pour découvrir des analogies à partir d’un problème. Merci. »

### EN
> "Analogy-Engine: Demo mode to explore without configuration, Live mode to generate analogies in real time. Dual Domain to compare two domains, Researcher to discover analogies from a problem. Thank you."

---

## Récapitulatif des requêtes de test

| Mode | Langue | Requête |
|------|--------|---------|
| **Dual Domain** | FR | Source : circuit électrique (tension, résistance, interrupteurs, piles). Cible : système hydraulique (pression, section étroite, vannes, pompes). |
| **Dual Domain** | EN | Source : electric circuit (voltage, resistor, switches, batteries). Target : hydraulic system (pressure, narrow section, valves, pumps). |
| **Researcher** | FR | « Comment transférer les principes des écosystèmes naturels (résilience, redondance, émergence) vers la conception de systèmes distribués tolérants aux pannes et auto-organisés ? » |
| **Researcher** | EN | « Which principles from natural ecosystems (resilience, redundancy, emergence) can be formally transferred to the design of fault-tolerant, self-organizing distributed systems? » |

---

## Checklist avant enregistrement

- [ ] MongoDB configuré dans `.env` (MONGODB_URI)
- [ ] Clé API Azure OpenAI et endpoint prêts
- [ ] App lancée : `streamlit run app.py`
- [ ] Connexion internet pour DuckDuckGo (sources)
- [ ] Fenêtre navigateur en plein écran ou résolution propre pour la capture

---

## Requêtes alternatives (si besoin)

### Dual Domain — Neurosciences ↔ Neuromorphique
- **Source (EN):** Biological neural networks learn through synaptic plasticity (STDP) with precise temporal windows. Neurons integrate inputs and fire spikes; dendrites receive, axons transmit.
- **Target (EN):** Memristor-based neuromorphic architectures reproduce analog computation and plasticity with ultra-low energy consumption. Crossbar arrays perform vector-matrix multiplication; conductance encodes weights.

### Researcher — Cyberdéfense adaptative
- **FR:** Comment les mécanismes de mémoire immunitaire (sélection clonale, mémoire adaptative) peuvent-ils inspirer la détection d’anomalies et les architectures de cyberdéfense avec apprentissage continu ?
- **EN:** How can immune memory mechanisms (clonal selection, adaptive memory) inspire anomaly detection and cyberdefense architectures with continuous learning?
