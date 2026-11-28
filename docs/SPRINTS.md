# 📋 SmartStock — Feuille de Route & Sprints du Projet

Projet IoT : **SmartStock — Stock Connecté par Pesée Automatique Réelle**  
Supervision : **Pr. SEBAA & Dr. MANSOUR**  
Équipe : **Brahimi O., Bouguerra Y., Manadi T., Guechari A., Douak N.**  
Objectif : **Note 20 / 20**

---

## 👥 Répartition des Rôles & Livrables Inchangés

| Membre | Rôle Technique Principal | Livrables de Management Attribués |
| :--- | :--- | :--- |
| **Brahimi Osema** | Chef d'Équipe & Front-End (UI/UX, Dashboards) | **L3** (Procès-Verbaux) & **L8** (Présentation Orale & Démo) |
| **Bouguerra Yassine** | Embarqué IoT & Mécanique (ESP32, FSR402) | **L5** (Document d'Orientation), Support L5 |
| **Manadi Tasnime** | Responsable Protocole IoT & Infrastructure MQTT | **L1** (Charte de Projet), Support L6 |
| **Guechari Alicia** | Développeuse Backend (API FastAPI & Contrat) | **L2** (Rapport d'Exécution Technique) |
| **Douak Nouh** | Base de Données (PostgreSQL) & DevOps (Docker) | **L4** (Plan de Projet / PERT / Gantt), **L6 & L7** (Suivi / Bilan) |

---

## 🚀 SPRINT 1 : Fondations, Cadrage & Simulateur IoT (J1 - J6)
*Objectif : Mettre en place le dépôt, cadrer les risques, assembler le capteur FSR402 et lancer le simulateur pour débloquer le logiciel.*

- [ ] **[Tasnime]** Définir la structure standard du payload JSON émis par l'ESP32 (`capteur_id`, `poids_brut`, `timestamp`, `status`)
- [ ] **[Tasnime]** Déployer le Broker Mosquitto MQTT en conteneur Docker (port 1883)
- [ ] **[Tasnime]** Développer le Simulateur Logiciel ESP32 en Python (générateur de pesées MQTT sans attendre le matériel)
- [ ] **[Yassine]** Construire l'étagère mécanique et fixer le capteur de force **FSR402** avec plot de contact rigide
- [ ] **[Yassine]** Câbler le pont diviseur (FSR402 + résistance 10kΩ) vers la broche ADC de l'ESP32 et tester la lecture brute
- [ ] **[Alicia]** Initialiser l'agent depuis `agent-exemple/` et configurer le manifeste `agent.manifest.json` (slug unique, filière iot)
- [ ] **[Alicia]** Développer les 5 endpoints obligatoires : `/health`, `/activate`, `/deactivate`, `/status`, `/config-schema`
- [ ] **[Nouh]** Concevoir le schéma relationnel PostgreSQL (`tenants`, `bacs_stock`, `mesures_historique`, `alertes_log`)
- [ ] **[Nouh]** Garantir l'isolation multi-tenant stricte par `tenant_id` sur toutes les requêtes SQL
- [ ] **[Osema]** Configurer le dépôt GitHub d'équipe selon `GUIDE_GITHUB_NOYAU.docx` et initialiser le tableau Kanban
- [ ] **[Osema]** Concevoir les maquettes UI/UX du Tableau de bord Entreprise (visualisation des bacs, niveaux et jauges)
- [ ] **[Tasnime]** Rédiger la Charte de Projet complète (**Livrable L1**) avec mitigation du risque matériel (FSR402)
- [ ] **[Yassine]** Rédiger le Document d'Orientation technique (**Livrable L5**)

---

## ⚙️ SPRINT 2 : Transmission Réelle, Étalonnage & Logique Métier (J7 - J12)
*Objectif : Émettre des pesées réelles depuis l'ESP32 vers Mosquitto et calculer automatiquement les quantités d'articles restants.*

- [ ] **[Yassine]** Étalonner le FSR402 avec des masses physiques étalons (courbe de conversion tension ADC -> grammes)
- [ ] **[Yassine]** Programmer la couche Wi-Fi et le client MQTT (`PubSubClient`) sur l'ESP32
- [ ] **[Yassine]** Implémenter la fonction de Tare physique automatique à l'allumage ou commande distante
- [ ] **[Tasnime]** Développer le service d'écoute Python (Subscriber `paho-mqtt`) pour transférer les pesées au backend
- [ ] **[Tasnime]** Tester l'étanchéité et l'absence de perte de paquets entre ESP32 et Mosquitto lors d'envois cadencés
- [ ] **[Alicia]** Implémenter l'enveloppe de réponse standard stricte : `{"status": "ok|error", "data": {...}, "error": null}`
- [ ] **[Alicia]** Implémenter la formule métier : `Quantité = (Poids Brut - Tare) / Poids Unitaire`
- [ ] **[Alicia]** Implémenter la détection automatique du seuil minimal d'alerte de stock
- [ ] **[Nouh]** Optimiser les scripts d'insertion SQL à haute fréquence pour historiser les pesées
- [ ] **[Nouh]** Créer le `Dockerfile` autonome et le fichier `docker-compose.yml` (Agent FastAPI + Mosquitto + PostgreSQL)
- [ ] **[Nouh]** Rédiger la Planification Complète du Projet (**Livrable L4**) : WBS, OBS, réseaux PERT et Gantt
- [ ] **[Osema]** Développer l'interface HTML/Jinja2 pour afficher le poids et les jauges de stock en temps réel
- [ ] **[Osema]** Implémenter le formulaire produit (saisie de la tare, du poids unitaire et du seuil critique)

---

## 🔗 SPRINT 3 : Interconnexion Noyau SaaS & Moteur d'Alertes (J13 - J18)
*Objectif : Connecter SmartStock à la plateforme centrale de l'enseignant, isoler les entreprises et émettre des alertes temps réel.*

- [ ] **[Yassine]** Appliquer un filtrage anti-bruit (moyenne glissante 10 échantillons) pour supprimer les vibrations mécaniques
- [ ] **[Tasnime]** Mettre en place l'isolation multi-tenant dans les topics MQTT (`company/{tenant_id}/shelf/{id}/weight`)
- [ ] **[Tasnime]** Programmer la gestion de reconnexion automatique en cas de micro-coupure Wi-Fi
- [ ] **[Alicia]** Connecter le Webhook d'alerte vers le Noyau : `POST /webhooks/agent-events` dès franchissement de seuil
- [ ] **[Alicia]** Implémenter les routes d'échange inter-agents : publication de `stock_level` et traitement de `/exchange/notify`
- [ ] **[Nouh]** Implémenter la purge / anonymisation réelle des données lors de l'appel `/tenant/deactivate`
- [ ] **[Nouh]** Rédiger le Rapport de Suivi d'Avancement (**Livrable L6**) avec KPIs et analyse des écarts
- [ ] **[Osema]** Intégrer le rafraîchissement dynamique des jauges web (AJAX/Fetch) lors des mouvements physiques
- [ ] **[Osema]** Rédiger et consolider les Procès-Verbaux hebdomadaires des réunions d'équipe (**Livrable L3**)

---

## 🏆 SPRINT 4 : Grand Test d'Intégration, Certification & Soutenance (J19 - J23)
*Objectif : Valider la chaîne complète bout-en-bout, certifier l'agent sur le Noyau et réussir la soutenance orale.*

- [ ] **[Toute l'équipe]** Grand test réel : Retrait d'un objet de l'étagère -> impulsion MQTT -> alerte émise en < 2 secondes
- [ ] **[Yassine]** Sécuriser la connectique de l'étagère FSR402 et préparer les objets de test étalonnés pour le jury
- [ ] **[Tasnime]** Mesurer et certifier la latence de bout-en-bout et la robustesse de transmission des données
- [ ] **[Alicia / Nouh]** Valider la conformité des 5 endpoints obligatoires et soumettre l'agent via `POST /agents/submit`
- [ ] **[Alicia]** Rédiger le Rapport d'Exécution Technique détaillé (**Livrable L2**)
- [ ] **[Nouh]** Produire le Bilan Final du Projet (**Livrable L7**) : retour d'expérience (REX) et leçons apprises
- [ ] **[Osema]** Préparer le support de présentation orale et scénariser la démonstration physique devant le jury (**Livrable L8**)
