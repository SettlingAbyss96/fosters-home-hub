#!/usr/bin/env bash
# Base packages on a fresh Debian 13 netinst. Safe to rerun.
# From the PC: ssh hub@ha-hub.local 'sudo bash -s' < host/00-base.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get full-upgrade -y -qq
apt-get install -y -qq curl git jq htop alsa-utils pciutils usbutils intel-microcode avahi-daemon unattended-upgrades

# Debian's security fixes install themselves. I went from October to December without this and found
# 93 updates waiting, 75 of them security ones, because Home Assistant only lists its own and nothing
# else here was looking. Security only, the rest can wait for a rerun of this script. It never
# restarts the box, so a new kernel sits there until something else does
cat >/etc/apt/apt.conf.d/52ha-hub-updates <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
#clear Unattended-Upgrade::Origins-Pattern;
Unattended-Upgrade::Origins-Pattern { "origin=Debian,codename=${distro_codename}-security,label=Debian-Security"; };
Unattended-Upgrade::Automatic-Reboot "false";
EOF
# Debian's own time is between 6 and 7 in the morning, which is right on top of the wake-up. Late
# morning instead, and not caught up at boot if it was missed
for t in apt-daily:10:30 apt-daily-upgrade:11:00; do
  install -d "/etc/systemd/system/${t%%:*}.timer.d"
  cat >"/etc/systemd/system/${t%%:*}.timer.d/ha-hub.conf" <<EOF
[Timer]
OnCalendar=
OnCalendar=*-*-* ${t#*:}
RandomizedDelaySec=10m
Persistent=false
EOF
done
systemctl daemon-reload
systemctl restart apt-daily.timer apt-daily-upgrade.timer

[ -f /var/run/reboot-required ] && echo "reboot required" || true
