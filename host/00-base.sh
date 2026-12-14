#!/usr/bin/env bash
# Base packages on a fresh Debian 13 netinst. Safe to rerun.
# From the PC: ssh hub@ha-hub.local 'sudo bash -s' < host/00-base.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get full-upgrade -y -qq
apt-get install -y -qq curl git jq htop alsa-utils pciutils usbutils intel-microcode avahi-daemon unattended-upgrades

# Security fixes install themselves: Home Assistant only lists its own updates, and 75 security
# ones once sat waiting for two months. The rest waits for a rerun of this script. It never
# restarts the box, so a new kernel sits there until something else does
cat >/etc/apt/apt.conf.d/52ha-hub-updates <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
#clear Unattended-Upgrade::Origins-Pattern;
Unattended-Upgrade::Origins-Pattern { "origin=Debian,codename=${distro_codename}-security,label=Debian-Security"; };
Unattended-Upgrade::Automatic-Reboot "false";
EOF
# Debian's own timer runs 6 to 7 in the morning, on top of the wake-up. Late morning instead, and
# not caught up at boot if missed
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
