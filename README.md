# Gazpar historique pour Home Assistant

**[English version](README.en.md)**

<img src="custom_components/gazpar_historique/brand/icon.png" width="96" alt="">

Complète l'intégration [Gazpar](https://github.com/ssenart/home-assistant-gazpar) : garde tout l'historique du compteur de gaz, le range dans les statistiques et calcule le coût.

**Projet personnel, non officiel. Il n'est ni fait, ni soutenu, ni approuvé par GRDF, par la CRE ou par l'auteur de l'intégration Gazpar.**

## Ce que ça donne

- consommation du dernier jour, sur 7 et 30 jours, du mois, de l'année et sur 12 mois, en kWh et en m³ ;
- comparaison avec l'an dernier, prévision de l'année, jour record ;
- index, coefficient de conversion et type de relevé ;
- coût en euros, avec un prix automatique ou saisi à la main ;
- l'historique dans les statistiques, utilisable dans le tableau de bord Énergie.

GRDF publie les relevés avec un ou plusieurs jours de retard : ce n'est pas du direct.

## Installation

1. Installe d'abord l'intégration [Gazpar](https://github.com/ssenart/home-assistant-gazpar) et ajoute-la. C'est sur **sa** page de configuration que tu mets ton compte GRDF et ton numéro de PCE.
2. Dans le Marketplace (anciennement HACS), menu ⋮ → **Dépôts personnalisés**, colle `https://github.com/stevSTANY/ha-gazpar-historique`, type **Intégration**, télécharge **Gazpar historique**, puis redémarre. Ou copie à la main le dossier `custom_components/gazpar_historique` dans celui de ta configuration.
3. Va dans **Paramètres → Appareils et services → Ajouter une intégration**, cherche **Gazpar historique**.

Il faut Home Assistant 2026.3 ou plus récent.

## Page de configuration

| Réglage | À quoi il sert |
| --- | --- |
| Suivre le prix officiel du gaz | Lit une fois par jour le prix repère de la CRE, le régulateur de l'énergie |
| Ton utilisation du gaz | « Cuisson ou eau chaude » ou « Chauffage » : le prix officiel n'est pas le même |
| Remise par kWh, hors taxes | La remise de ton contrat par rapport au prix repère, 0 sinon |

Le bouton **Configurer** permet de tout changer plus tard. Pour un contrat à prix fixe, coupe le prix automatique et saisis ton prix dans les champs « Prix du kWh TTC » et « Abonnement par mois TTC ».

## Vie privée

- Cette intégration ne demande et ne garde aucun identifiant. Elle ne se connecte jamais à GRDF : elle lit ce que Gazpar a déjà téléchargé.
- Elle télécharge seulement le fichier public des prix sur cre.fr, sans rien envoyer sur toi.
- L'historique des relevés reste sur ton Home Assistant.

## Mentions légales

- « Gazpar » et « GRDF » sont cités uniquement pour dire avec quoi l'intégration fonctionne. Ces noms appartiennent à leurs propriétaires. Aucun logo n'est repris : l'icône a été dessinée pour ce projet.
- Prix : fichier public « prix repère de vente de gaz » de la [Commission de régulation de l'énergie](https://www.cre.fr). Il n'est pas copié dans ce dépôt.
- Le coût est une estimation. Seules les factures de ton fournisseur font foi.
- Aucun code de l'intégration Gazpar (licence MIT, Stéphane Senart) n'est repris ici.
- Le code est sous licence MIT, sans garantie (voir [LICENSE](LICENSE)).

## Tests

```
python tests/run_calc.py
python tests/run_cre.py OPEN_DATA_GRDF.xlsx
pip install pytest-homeassistant-custom-component && pytest
```
