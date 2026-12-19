<div align="center">
  <img src="docs/assets/logo.svg" width="56" alt="">
  <h1>WorldMap</h1>
  <p><strong>Minecraft Java 1.21.1 · Windows · Python 3.12 · Version 0.3</strong></p>
  <p>Créez une carte de surface et des reliefs lointains à partir des régions déjà enregistrées de votre monde.</p>
  <p><a href="https://bozak45.github.io/WorldMap/">Voir le site</a> · <a href="https://bozak45.github.io/WorldMap/WorldMap-0.3.zip"><strong>Télécharger WorldMap 0.3</strong></a> · <a href="#installation">Installation</a> · <a href="#réparer-un-export-distant-horizons">Réparation</a> · <a href="WorldMap/LIRE-MOI.txt">Guide complet</a></p>
</div>

WorldMap lit les fichiers Anvil d’une dimension en local. Il convient notamment aux mondes créés avec WorldPainter. Aucun joueur connecté ni parcours par téléportations n’est nécessaire.

| Sortie | Version utilisée | Résultat |
| --- | --- | --- |
| Xaero’s World Map | Fabric 1.47.0 | Tuiles de surface ZIP avec relief et biomes |
| Distant Horizons | 3.4.1 | DistantHorizons.sqlite avec niveaux de détail 0 à 8 |

## Le monde de Bozak45

<div align="center">
  <table>
    <tr><th>Carte pour Xaero’s World Map</th><th>Vue aérienne en jeu</th></tr>
    <tr>
      <td align="center"><img src="docs/assets/xaero.jpg" width="256" alt="Archipel de Bozak45 sur la carte Xaero"></td>
      <td align="center"><img src="docs/assets/survol.jpg" width="256" alt="Archipel de Bozak45 à travers les nuages"></td>
    </tr>
  </table>
</div>

| Paysages et constructions | Rendus à distance |
| --- | --- |
| ![La cité fortifiée](docs/assets/cite.jpg) | ![Le port](docs/assets/port.jpg) |
| ![Les forêts](docs/assets/forets.jpg) | ![Le volcan](docs/assets/volcan.jpg) |
| ![Vallée de Bozak45](docs/assets/vallee.jpg) | ![Marais de Bozak45](docs/assets/marais.jpg) |

Carte et captures de jeu par [@Bozak45](https://github.com/Bozak45). Les vues de la vallée et des marais datent d’avant la correction des ombres. Le monde reste privé.

## Confidentialité

Le site et le dépôt montrent des captures en résolution réduite. Les fichiers du monde de démonstration restent privés. L’archive Windows distribuée aux joueurs ne contient aucun monde, aucune capture de jeu et aucune base de joueur. Le logiciel crée une base vide sur votre ordinateur à partir du schéma SQL fourni.

Les fichiers de région, cartes Xaero, bases DH et journaux peuvent révéler le terrain ou le nom du serveur. Gardez-les hors du dépôt et choisissez une destination locale pour la conversion.

## Installation

1. Installez Python 3.12 x64 avec Tcl/Tk, pip et le lanceur Windows. Vous pouvez utiliser PowerShell avec `winget install -e --id Python.Python.3.12`.
2. Téléchargez [l’archive Windows](https://bozak45.github.io/WorldMap/WorldMap-0.3.zip). Extrayez tout son contenu.
3. Double-cliquez sur **Lancer.cmd**. Le premier lancement télécharge les dépendances dans un environnement local.
4. Choisissez un fichier `.mca` pour tester, puis une copie stable du dossier `region` de la dimension pour la conversion complète. Sélectionnez une destination distincte et les formats souhaités.
5. Commencez avec deux processus. Cliquez sur **Générer** et consultez le journal à la fin.

## Installer un export

Fermez Minecraft. Sauvegardez les dossiers des mods hors du profil et commencez avec un profil de test. Les noms de dossiers dépendent du serveur et de la dimension.

- **Xaero** — Placez les tuiles ZIP sans les extraire dans le dossier de surface actif sous `xaero/world-map/`. Conservez les anciennes tuiles à part.
- **Distant Horizons** — Utilisez **Diagnostic DH…** pour repérer la base dans `Distant_Horizons_server_data`. Mettez de côté ensemble l’ancienne base et ses éventuels fichiers de transaction. Copiez uniquement le nouveau `DistantHorizons.sqlite`. Ne mélangez jamais deux générations de fichiers.

## Réparer un export Distant Horizons

Cliquez sur **Réparer DH…**, sélectionnez une sauvegarde stable de la base SQLite, choisissez la destination et cliquez sur **Générer**. Le logiciel corrige l’éclairage simplifié des anciens exports et recalcule les huit niveaux éloignés. Il conserve la base source.

Seules les zones présentes au niveau 0 sont reprises. Les données annexes telles que les balises sont exclues. Pour récupérer l’éclairage artificiel absent de la base, repartez des régions contenant les données `BlockLight`.

## Ligne de commande

Depuis le dossier WorldMap après le premier démarrage, pour convertir les deux formats avec quatre processus ou réparer une base existante, utilisez l’une de ces commandes.

```powershell
.\.venv\Scripts\python.exe generator.py "D:\Copie\world\region" "D:\Exports" 4
.\.venv\Scripts\python.exe generator.py "D:\Ancien\DistantHorizons.sqlite" "D:\Exports" 4
```

## Validation et limites

La conversion a été contrôlée hors ligne. Le rendu peut varier en jeu selon le profil, les mods et les shaders.

- Le programme utilise les chunks existants et ne génère pas les zones manquantes depuis une seed.
- Les cartes souterraines, les chunks externes .mcc, LZ4 et les anciens formats ne sont pas pris en charge.
- La lumière, le biome en profondeur et les reliefs lointains sont approximatifs. Une interruption ne permet pas de reprendre après fermeture.
- Le ZIP contient le code Python et un schéma SQLite sans terrain. Aucun mod, monde ou cache de joueur n’est fourni.

## Historique

| Version | Changement |
| --- | --- |
| 0.3 | Éclairage latéral, ombres sous la végétation et lecture de BlockLight |
| 0.2.1 | Réparation des bases contenant déjà des niveaux éloignés |
| 0.2 | Huit niveaux de détail supplémentaires et diagnostic des caches |
| 0.1 | Première conversion des régions vers Xaero et DH |

## Page du projet

Le [site de WorldMap](https://bozak45.github.io/WorldMap/) est publié depuis le dossier `docs/`.

Le fichier `docs/WorldMap-0.3.zip` contient uniquement les fichiers du logiciel dans `WorldMap/`. Après modification du programme, actualisez cette archive avant de publier.

Projet indépendant, sans affiliation avec Mojang, Microsoft ou les auteurs des mods.
