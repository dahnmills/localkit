# Handoff: Jeremy's home setup (for a Claude Code session running on the Pi)

You are running on the Raspberry Pi 4 (`domotique`, user `jeremy`). Talk to the user in French.
Prefer doing things yourself over asking the user to type commands. Before any change that is
hard to undo (device firmware, network, deleting data), explain it in one line and get a yes.

## Network
- Livebox (router, DHCP .100-.250, no custom DNS possible): 192.168.1.1
- Pi: 192.168.1.8 (DHCP reservation) + 192.168.1.50 (extra IP for the Localkit broker), Wi-Fi
  connection `netplan-wlan0-Livebox-7770_5GHz`, powersave off
- Philips Hue bridge: 192.168.1.12 · Synology NAS DS223: 192.168.1.9
- Purobot Crystal (T7) litter box: 192.168.1.105

## Stack (`~/localkit/deploy/raspberry-pi`, docker compose, `.env` holds secrets - never print them)
- Home Assistant (host network) http://192.168.1.8:8123, config in `./data/homeassistant`
- Mosquitto (users `localkit`, `homeassistant`; passwords in `.env`), HA MQTT integration done
- AdGuard Home http://192.168.1.8:3000 (rewrites: api.eu-pet.com, api-eu.petkt.com -> .8;
  *.iot-as-mqtt.eu-central-1.aliyuncs.com -> .50). Only the litter box uses it as DNS.
- Localkit (built from this fork, branch `feat/t7-sandtray-diagnostics`) http://192.168.1.8:8080
  + localkit-broker (.50:443) + Garage S3
- Localkit only announces devices to HA at startup: after adding a device, `docker compose restart localkit`.

## Purobot Crystal
- Runs Localkit permanently via `/system/app_init.sh` (see `deploy/purobot-t7/README.fr.md`):
  stock firmware-420 `ctrl` with the embedded CA swapped for the Sensou CA. Telnet root access.
- Upstream `ctrl_patched` breaks Wi-Fi on firmware 420: never use it.
- Its tray has no NFC tag, so it refuses to clean (`liter_U`). Do not try to bypass the
  NFC/consumable check; the user should get a replacement tray or tag from Petkit.

## Next goals (user's wishes)
1. Add the Hue bridge to HA (the user must press the bridge button when asked), organise
   areas/rooms and entity names.
2. Build an elegant, practical wall dashboard for an Android tablet at the entrance (Fully Kiosk):
   design mockup at https://claude.ai/artifact/BYBySCc7boXS8yw8DcZVFS (artboard "V2 - tablette
   de l'entrée"): big clock + weather, ambiance scenes (Soirée/Film/Lecture/Nuit) that also tint
   the background, big room tiles (tap = toggle, long press = brightness/colour/per lamp),
   "Je sors"/"Je rentre", litter card, night mode, alerts only when needed.
   Plan: custom theme + a custom Lovelace card in `/config/www` (no HACS needed), scenes and
   automations in YAML.
3. Second tablet screen (artboard "V3 - volets & ambiances"): electric roller shutters
   (planned LoraTap modules, Zigbee version preferred -> needs a Zigbee USB dongle on the Pi +
   ZHA or Zigbee2MQTT) drawn as windows whose shutter follows the real position, with
   up/stop/down + slider + "Tout ouvrir / Mi-ombre / Tout fermer"; per-room Hue scene picker
   (colour swatches) + brightness; "Synchro TV" toggle (Hue entertainment area / Sync Box,
   depending on the user's hardware - ask).
