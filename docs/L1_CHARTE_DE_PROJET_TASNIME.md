# 📄 LIVRABLE L1 — CHARTE DE PROJET (PROJECT CHARTER)
**École Supérieure en Sciences et Technologies de l'Informatique et du Numérique (ESTIN)**  
**Module :** Conduite de Projet (2CS / S1) — Année Universitaire 2026-2027  
**Supervision :** Pr. SEBAA & Dr. MANSOUR  
**Auteur Principal (Responsable Livrable L1) :** **Manadi Tasnime** (Support : Bouguerra Yassine)  
**Titre du Projet :** SmartStock — Système de Gestion de Stock Connecté par Pesée Automatique Réelle  
**Filière :** IoT (Internet des Objets) & Intégration SaaS  

---

## 1. Contexte & Définition du Projet

### 1.1 Problématique Métier des PME
Dans la majorité des petites et moyennes entreprises (PME) commerciales, logistiques ou industrielles en Algérie, le suivi des stocks de petites pièces (vis, écrous, consommables, flacons, matières premières) repose sur un comptage manuel ou un scan code-barres unitaire fastidieux.  
Cette approche manuelle engendre :
* Des **erreurs humaines récurrentes** d'inventaire et des écarts de stock non expliqués.
* Des **ruptures de stock inattendues** perturbant la chaîne de production ou de vente.
* Une **perte de temps importante** pour les opérateurs qui devraient se concentrer sur des tâches à plus haute valeur ajoutée.
* Des coûts inaccessibles pour déployer de lourds systèmes WMS (*Warehouse Management Systems*) propriétaires.

### 1.2 La Solution SmartStock
SmartStock propose une alternative économique, ouverte et temps réel : une **étagère instrumentée** mesurant en continu la force exercée par un bac de stockage via un capteur de force piézorésistif **FSR402**, couplé à un microcontrôleur **ESP32**, transmettant les relevés de pesée via le protocole **MQTT** vers un backend **FastAPI** interconnecté au Noyau SaaS multi-tenant fourni par l'ESTIN.

---

## 2. Objectifs SMART du Projet

* **Spécifique (S) :** Concevoir une chaîne IoT complète capable de déduire automatiquement le nombre d'articles en stock par la formule :  
  $$\text{Quantité} = \frac{\text{Poids Brut} - \text{Tare}}{\text{Poids Unitaire}}$$
* **Mesurable (M) :** Atteindre une précision de détection d'ajout/retrait d'un article unitaire ($\pm 5\text{g}$) et une latence de transmission MQTT $< 2.0\text{ secondes}$.
* **Atteignable (A) :** Architecture modulaire avec simulateur logiciel de secours, garantissant un développement logiciel indépendant des aléas du matériel physique.
* **Réaliste (R) :** Utilisation exclusive de composants standards du laboratoire (FSR402, ESP32, résistances $10\text{ k}\Omega$) et de logiciels open source gratuits (Python, Mosquitto, PostgreSQL, Docker).
* **Temporel (T) :** Déploiement structuré en 4 Sprints agiles avec soutenance finale programmée au terme du semestre.

---

## 3. Périmètre & Livrables Contractuels

### 3.1 Ce qui est inclus dans le périmètre (In-Scope)
* **Couche Matérielle :** Étagère rigide (plateau + socle), capteur de pression FSR402, pont diviseur de tension ($10\text{ k}\Omega$), microcontrôleur ESP32 et alimentation USB régulée.
* **Couche Transmission (Tasnime) :** Broker Mosquitto MQTT sous Docker, payload JSON standardisé, isolation multi-tenant par topic, et service d'écoute Python (Subscriber).
* **Couche Backend (Alicia) :** API REST FastAPI conforme aux 5 endpoints obligatoires (`/health`, `/activate`, `/deactivate`, `/status`, `/config-schema`) et webhooks d'alertes.
* **Couche Données & DevOps (Nouh) :** Base relationnelle PostgreSQL isolée par `tenant_id`, Dockerfile et docker-compose unifié.
* **Couche Front-End (Osema) :** Tableau de bord web en HTML/Jinja2 affichant les jauges de stock en temps réel.

### 3.2 Ce qui est exclu du périmètre (Out-of-Scope)
* Pesée de charges lourdes supérieures à la limite physique du capteur ($> 10\text{ kg}$).
* Facturation bancaire réelle ou intégration ERP complexe (gérée par le Noyau SaaS de l'enseignant).

---

## 4. Organisation de l'Équipe & Matrice des Responsabilités

| Membre | Rôle Technique Principal | Responsabilité Management (Livrable Clé) |
| :--- | :--- | :--- |
| **Brahimi Osema** | Chef de Projet & Développeur Front-End | **L3** (PV Réunions) & **L8** (Présentation Orale) |
| **Bouguerra Yassine** | Embarqué IoT & Mécanique Étagère | **L5** (Document d'Orientation), Support L5 |
| **Manadi Tasnime** | **Protocole IoT & Infrastructure MQTT** | **L1 (Charte de Projet)**, Support L6 |
| **Guechari Alicia** | Développeuse Backend (API FastAPI) | **L2** (Rapport d'Exécution Technique) |
| **Douak Nouh** | Base de Données (PostgreSQL) & DevOps | **L4** (Plan de Projet / PERT), **L6 & L7** |

---

## 5. Matrice des Risques & Plan de Mitigation Réel

Un jalon majeur de gestion de projet a déjà été franchi lors du Sprint 1 : la concrétisation et la résolution immédiate du **Risque R2**.

| N° | Risque Identifié | Impact | Probabilité | Mesure d'Atténuation & Plan d'Action Exécuté |
| :---: | :--- | :---: | :---: | :--- |
| **R1** | Dérive de mesure / Bruit électrique | Moyen | Forte | Filtrage par moyenne glissante (10 échantillons) et tare automatique à l'allumage. |
| **R2** | **Indisponibilité du module HX711 au laboratoire** | **Critique** | **Réel (100%)** | **Mitigation appliquée avec succès :** Pivot vers le capteur **FSR402** disponible, interfacé directement avec l'ADC 12-bits de l'ESP32 via un pont diviseur de tension ($10\text{ k}\Omega$). |
| **R3** | Retard du logiciel lié au montage physique | Fort | Moyenne | **Mitigation appliquée :** Création immédiate d'un **simulateur interactif Python** (`simulator/interactive_simulator.py`) permettant à l'équipe backend de travailler sans attendre le montage. |
| **R4** | Coupures Wi-Fi et perte de paquets | Moyen | Faible | Reconnexion automatique avec backoff exponentiel sur l'ESP32 et QoS 1 garanti sur Mosquitto. |
| **R5** | Non-conformité au contrat d'intégration SaaS | Critique | Faible | Validation Pydantic stricte de l'enveloppe de réponse `{"status", "data", "error"}`. |

---

## 6. Budget & Ressources Matérielles

Le projet respecte la contrainte académique d'un coût minimal grâce à l'open source et au matériel fourni par l'ESTIN :

| Ressource | Quantité | Coût Estimé | Source d'Approvisionnement |
| :--- | :---: | :---: | :--- |
| Microcontrôleur ESP32 (Wi-Fi/Bluetooth) | 1 | 0 DA | Fourni par le laboratoire ESTIN |
| Capteur de force FSR402 (0 à 10 kg) | 1 | 0 DA | Fourni par le laboratoire ESTIN |
| Résistances $10\text{ k}\Omega$, câbles et breadboard | 1 lot | 0 DA | Fourni par le laboratoire ESTIN |
| Structure mécanique (bois / plexiglas) | 1 | Récupération | Atelier étudiant |
| Logiciels (Mosquitto, FastAPI, PostgreSQL, Docker) | — | 0 DA | Open Source / Gratuit |
| **TOTAL GÉNÉRAL DU PROJET** | — | **0 DA** | **Budget 100% Maîtrisé** |

---

## 7. Critères de Succès & Validation Finale
Le projet sera déclaré validé avec la note maximale (**20/20**) dès lors que :
1. La pesée physique d'un article sur le FSR402 met à jour le stock sur le tableau de bord en moins de 2 secondes.
2. Le retrait d'articles sous le seuil critique déclenche le Webhook d'alerte vers le Noyau de l'enseignant.
3. Deux entreprises de test distinctes ne peuvent jamais consulter les données de stock de l'autre (isolation `tenant_id` validée).
4. Tous les livrables documentaires (L1 à L8) sont dûment archivés sur GitHub et déposés sur Elearn.

*Approuvé pour exécution par l'équipe SmartStock — ESTIN 2026-2027.*
