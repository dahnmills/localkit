# Purobot Crystal (T7) sur LocalKit, firmware 420

Le script officiel (`tool.localkit.io/scripts/t7/1.0.0/install`) ne marche pas sur le
firmware 420 :
- il essaie d'installer un `app_init.sh` que le serveur ne fournit pas (404) ;
- son `ctrl_patched` est compilé pour un firmware plus ancien : sur le 420, il coupe le
  Wi-Fi et efface la configuration Wi-Fi.

Ce dossier contient la méthode qui fonctionne : on prend le `ctrl` d'origine de la
litière et on remplace uniquement son certificat intégré (GlobalSign Root CA, 1280
octets) par celui de LocalKit (Sensou, 1280 octets aussi).

Les binaires Petkit (`ctrl`) ne sont pas dans le dépôt : ils sont récupérés sur ta
litière et sur le serveur LocalKit.

## Prérequis

- Stack du dossier `deploy/raspberry-pi` en place (LocalKit, broker, AdGuard).
- Réécritures AdGuard : `api.eu-pet.com` et `api-eu.petkt.com` vers l'IP de LocalKit,
  `*.iot-as-mqtt.eu-central-1.aliyuncs.com` vers l'IP du broker.
- Accès telnet à la litière (`root`, mot de passe sur la page LocalKit de la T7).
- Dans `app_init.sh`, `LK_DNS` = IP d'AdGuard.

## 1. Sur le Pi : construire le ctrl

Dans telnet sur la litière : `busybox httpd -p 8766 -h /app/bin`

```bash
mkdir -p ~/t7 && cd ~/t7
wget -q http://IP_LITIERE:8766/ctrl -O ctrl_stock
wget -q http://IP_LITIERE:8766/ca.crt -O ca_stock.crt
curl -s -O http://tool.localkit.io/scripts/t7/1.0.0/install/files/ctrl_patched
python3 ~/localkit/deploy/purobot-t7/build_ctrl.py ctrl_stock ctrl_patched ctrl_lk sensou_ca.pem
cat ca_stock.crt sensou_ca.pem > ca_lk.crt
cp ~/localkit/deploy/purobot-t7/app_init.sh .
python3 -m http.server 8000
```

## 2. Dans telnet sur la litière : installer en mode essai

```sh
mkdir -p /system/localkit/bin && cd /system/localkit
wget -q -O bin/ctrl http://IP_PI:8000/ctrl_lk && chmod +x bin/ctrl
wget -q -O ca.crt http://IP_PI:8000/ca_lk.crt
wget -q -O /system/app_init.sh http://IP_PI:8000/app_init.sh && chmod +x /system/app_init.sh
touch /system/localkit/try && sync && reboot
```

Le mode essai ne dure qu'un démarrage : si ça ne marche pas, débrancher puis
rebrancher remet la litière d'origine.

## 3. Si la litière apparaît dans LocalKit : rendre permanent

```sh
touch /system/localkit/keep && sync
```

## Revenir à l'origine

```sh
rm -rf /system/app_init.sh /system/localkit; sync; reboot
```

Testé sur une Purobot Crystal Duo, firmware 420 (app_ver 261901).
