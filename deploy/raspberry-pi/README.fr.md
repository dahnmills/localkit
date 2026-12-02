# Tout installer sur un Raspberry Pi 4

Home Assistant + Mosquitto + AdGuard Home (DNS) + LocalKit (avec le diagnostic du bac de la Purobot Crystal), sur un seul Raspberry Pi 4 avec Docker.

> Basé sur la doc officielle (https://localkit.io/overview/installation.html). Seule différence : la doc officielle donne une IP à LocalKit et au broker via un réseau `macvlan` ; ici LocalKit utilise l'IP du Pi et on ajoute au Pi une 2e IP pour le broker. C'est plus simple et ça permet à LocalKit de joindre Mosquitto sur le Pi sans bidouille.

## Ce qu'il te faut

- Raspberry Pi 4 (8 Go) + **SSD USB** (plus fiable qu'une carte SD) + alim officielle
- Pi branché **en Ethernet** sur la box
- **2 adresses IP** sur ton réseau. Exemple utilisé partout ici (adapte si ta box est en `192.168.0.x`, etc.) :

| IP | Rôle |
|---|---|
| `192.168.1.8` | Le Pi : Home Assistant, Mosquitto, AdGuard **et LocalKit** |
| `192.168.1.50` | Broker LocalKit (remplace le MQTT Petkit) |

Pourquoi 2 : la litière attend LocalKit et le broker tous les deux sur le port 443, et une IP ne peut en servir qu'un.

## 1. Installer Raspberry Pi OS

1. Sur ton ordi, installe **Raspberry Pi Imager**.
2. Choisis **Raspberry Pi OS Lite (64-bit)** et le SSD comme cible.
3. Dans les réglages (roue dentée) : nom d'hôte `domotique`, utilisateur + mot de passe, **active SSH**.
4. Branche le SSD sur un port USB 3 (bleu) du Pi, démarre, puis connecte-toi :

```bash
ssh ton-utilisateur@domotique.local
```

5. Mets à jour :

```bash
sudo apt update && sudo apt full-upgrade -y
```

## 2. IP fixe du Pi + IP du broker

1. **IP du Pi (dans la box, quelques clics)** : interface de la box → Réseau → DHCP → **Baux statiques**, attribue une IP fixe à `domotique` (exemple : `192.168.1.8`).
2. **IP du broker** : choisis une IP libre **hors de la plage DHCP** de la box (sur une Livebox, la plage est souvent `.100` à `.250` : prends par exemple `192.168.1.50`). Vérifie qu'elle est libre :

```bash
ping -c1 -W1 192.168.1.50 >/dev/null && echo OCCUPÉE || echo libre
```

3. Repère le nom de la connexion réseau du Pi (la ligne `wlan0` en Wi-Fi, `eth0` en câble) :

```bash
nmcli -t -f NAME,DEVICE con show
```

4. Ajoute l'IP du broker (remplace `NOM` ; `wifi.powersave 2` évite que le Wi-Fi s'endorme, retire-le en Ethernet) :

```bash
sudo nmcli con mod "NOM" +ipv4.addresses 192.168.1.50/24 wifi.powersave 2 && sudo nmcli con up "NOM"
```

5. Vérifie que les 2 IP apparaissent (`wlan0` ou `eth0`) :

```bash
ip -4 addr show wlan0
```

## 3. Installer Docker

```bash
curl -fsSL https://get.docker.com | sudo sh
```

```bash
sudo usermod -aG docker $USER
```

Déconnecte-toi puis reconnecte-toi en SSH pour que le groupe soit pris en compte.

## 4. Récupérer le fork et préparer les secrets

```bash
git clone -b feat/t7-sandtray-diagnostics https://github.com/dahnmills/localkit.git ~/localkit
```

```bash
cd ~/localkit/deploy/raspberry-pi && cp .env.example .env
```

Génère les secrets et colle chaque valeur dans `.env` (`nano .env`) :

```bash
echo "APP_KEY=base64:$(openssl rand -base64 32)"
echo "MQTT_LOCALKIT_PASSWORD=$(openssl rand -hex 16)"
echo "GARAGE_ACCESS_KEY=GK$(openssl rand -hex 12)"
echo "GARAGE_SECRET_KEY=$(openssl rand -hex 32)"
echo "GARAGE_RPC_SECRET=$(openssl rand -hex 32)"
```

Vérifie aussi `PI_IP`, `LOCALKIT_IP` (= l'IP du Pi), `BROKER_IP` et `TZ` dans `.env`.

## 5. Créer les utilisateurs MQTT

Deux utilisateurs (la doc LocalKit recommande de séparer) : `localkit` et `homeassistant`. Les mots de passe sont lus dans le `.env`.

```bash
echo "MQTT_HA_PASSWORD=$(openssl rand -hex 12)" >> .env
```

```bash
docker compose run --rm mosquitto mosquitto_passwd -c -b /mosquitto/config/passwd localkit "$(grep ^MQTT_LOCALKIT_PASSWORD= .env | cut -d= -f2)"
```

```bash
docker compose run --rm mosquitto mosquitto_passwd -b /mosquitto/config/passwd homeassistant "$(grep ^MQTT_HA_PASSWORD= .env | cut -d= -f2)"
```

Droits du fichier (Mosquitto lit le fichier avec son propre compte ; ignore les avertissements « owner is not root ») :

```bash
docker compose run --rm mosquitto sh -c "chown mosquitto:mosquitto /mosquitto/config/passwd && chmod 0700 /mosquitto/config/passwd"
```

Vérifie (2 lignes : `localkit`, `homeassistant`) :

```bash
sudo cut -d: -f1 mosquitto/passwd
```

## 6. Lancer tout

Le premier lancement compile l'image LocalKit depuis ton fork (compte 10 à 20 min sur un Pi 4) :

```bash
docker compose up -d --build
```

```bash
docker compose ps
```

Tous les services doivent être `running`. En cas de souci : `docker compose logs -f localkit` (ou le nom du service).

### Première fois seulement : créer la base de données LocalKit

LocalKit ne crée pas sa base tout seul. Sans elle, il reste « unhealthy » avec l'erreur `Database file ... does not exist`.

```bash
docker compose exec localkit sh -c "touch storage/database/localkit.sqlite && php artisan migrate --force"
```

```bash
docker compose restart localkit
```

Après 1 à 2 minutes, `docker compose ps localkit` doit afficher `(healthy)`.

## 7. Configurer AdGuard Home (le DNS)

C'est ce qui fait croire aux appareils Petkit qu'ils parlent au cloud Petkit alors qu'ils parlent à LocalKit.

1. Ouvre `http://192.168.1.8:3000` et suis l'assistant.
   - Interface web : **port 3000** (surtout pas 80).
   - Serveur DNS : port 53, toutes interfaces.
2. **Filtres → Réécritures DNS**, ajoute :

| Domaine | Réponse |
|---|---|
| `api.eu-pet.com` | `192.168.1.8` |
| `api-eu.petkt.com` | `192.168.1.8` |
| `*.iot-as-mqtt.eu-central-1.aliyuncs.com` | `192.168.1.50` |

3. Sur ta **box** : dans les réglages DHCP, mets `192.168.1.8` comme serveur DNS, puis redémarre la litière pour qu'elle le prenne.

> La région `eu-central-1` peut varier selon l'appareil. Vérifie dans les logs AdGuard (Journal des requêtes) quels domaines la litière demande.

## 8. LocalKit

Crée ton compte admin :

```bash
docker exec -it localkit php artisan make:filament-user
```

Interface : `http://192.168.1.8:8080`

## 9. Home Assistant

1. Ouvre `http://192.168.1.8:8123` et crée ton compte.
2. **Paramètres → Appareils et services → Ajouter → MQTT** :
   - Broker : `localhost`, port `1883`
   - Utilisateur `homeassistant` + son mot de passe
3. Les appareils LocalKit apparaissent automatiquement (MQTT discovery).

## 10. Passer la Purobot Crystal en local

La T7 ne se met pas à jour par OTA : elle se « décloude » via telnet. **Suis la page officielle**, qui est à jour : https://localkit.io/devices/purobot-crystal.html

En résumé :
1. Dans LocalKit, ajoute le sous-domaine de l'appareil, puis la réécriture DNS correspondante vers `192.168.1.50` dans AdGuard.
2. Bloque dans AdGuard l'adresse MQTT cloud d'origine de l'appareil **avant** l'étape suivante.
3. Connecte-toi en telnet à la litière (identifiants sur la page officielle) et lance le script d'installation LocalKit, puis redémarre.

> Le script est téléchargé depuis `tool.localkit.io` et exécuté en root sur la litière : c'est le fonctionnement prévu par le projet, mais c'est à toi de décider si tu lui fais confiance.

## 11. Test du bac sans tag NFC (le but du fork)

1. Litière en marche et visible dans LocalKit.
2. Mets le bac (sans tag) et lance un nettoyage, attends l'erreur.
3. Dans LocalKit → page **Logs**, ouvre `sandtray-AAAA-MM-JJ.log` (ou `docker exec localkit sh -c 'cat storage/logs/sandtray-*.log'`).
4. Envoie-moi le contenu. On saura si :
   - la litière appelle `dev_sand_tray_auth` → on peut sans doute la débloquer côté LocalKit ;
   - ou elle bloque seule, sans rien demander → seul un nouveau tag réglera le problème.

Pour couper le diagnostic après : `LOCALKIT_SANDTRAY_DIAGNOSTICS=false` dans `docker-compose.yml`, puis `docker compose up -d`.

## Mises à jour

```bash
cd ~/localkit && git pull && cd deploy/raspberry-pi && docker compose pull && docker compose up -d --build && docker compose exec localkit php artisan migrate --force
```

## Sauvegardes (vers le NAS)

Tout l'état est dans `~/localkit/deploy/raspberry-pi/data/` + les volumes Docker `localkit-database` et `localkit-logs`. Home Assistant a aussi ses propres sauvegardes (Paramètres → Système → Sauvegardes) : copie-les vers un dossier partagé du DS223.
