#!/bin/sh
# Localkit T7 (stock ctrl + Sensou CA). Install as /system/app_init.sh.
# Undo: rm /system/app_init.sh && reboot
# Modes: /system/localkit/keep = always Localkit; /system/localkit/try = Localkit
# for the next boot only (falls back to stock on the following boot).
LK=/system/localkit
LK_DNS=192.168.1.8
USE_LK=0
if [ -f $LK/keep ]; then USE_LK=1
elif [ -f $LK/try ]; then rm -f $LK/try; sync; USE_LK=1
fi
[ $USE_LK = 1 ] || exec /app/script/app_init.sh
# Force this device's DNS to AdGuard, read-only so udhcpc cannot overwrite it
(
  i=0
  while [ ! -s /tmp/resolv.conf ] && [ $i -lt 120 ]; do sleep 1; i=$((i+1)); done
  [ -e /tmp/resolv.conf ] || touch /tmp/resolv.conf
  echo "nameserver $LK_DNS" > /tmp/lk-resolv.conf
  grep -q " /tmp/resolv.conf " /proc/mounts || mount -o bind /tmp/lk-resolv.conf /tmp/resolv.conf
  mount -o remount,ro,bind /tmp/resolv.conf
) &
[ -f $LK/ca.crt ] && mount -o bind $LK/ca.crt /app/bin/ca.crt
# Same as /app/script/app_init.sh + app_start.sh, with our ctrl
/app/script/update_bootargs.sh
mount /app/etc/sensor/ /etc/sensor/
insmod /syslib/modules/tx-isp-t31.ko
insmod /syslib/modules/sensor_gc1084_t31.ko
insmod /syslib/modules/audio.ko
insmod /syslib/modules/avpu.ko
insmod /syslib/modules/pk_pwm_core.ko
insmod /syslib/modules/pk_pwm_hal.ko
[ -f /system/wpa_supplicant.conf ] && /app/script/wifi_connect.sh &
export LD_LIBRARY_PATH='/app/bin:/syslib/lib:/system/alg_lib:/lib'
cd /app/bin
./watchdog &
./ble &
./media &
$LK/bin/ctrl &
[ -f /app/bin/agora ] && ./agora &
sleep 10
/app/script/mount_alg.sh &
