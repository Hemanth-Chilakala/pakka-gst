#!/usr/bin/env bash
# Boot script for the CPU inference VM: packages once, idle auto-shutdown always.
set -u
cat > /usr/local/bin/idle-stop.sh <<'IDLE'
#!/usr/bin/env bash
# Power off after ~60 idle minutes: low 15-min load and no open SSH session.
S=/run/idle-count; n=$(cat $S 2>/dev/null || echo 0)
load=$(cut -d' ' -f3 /proc/loadavg)
ssh_open=$(ss -Htn state established '( sport = :22 )' | wc -l)
if awk "BEGIN{exit !($load < 0.20)}" && [ "$ssh_open" -eq 0 ]; then n=$((n+1)); else n=0; fi
echo $n > $S
[ "$n" -ge 6 ] && { logger "idle-stop: powering off"; shutdown -h now; }
exit 0
IDLE
chmod +x /usr/local/bin/idle-stop.sh
echo '*/10 * * * * root /usr/local/bin/idle-stop.sh' > /etc/cron.d/idle-stop
if [ ! -f /var/lib/pakka-ready ]; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -y -q python3-venv python3-dev build-essential git rsync tmux jq ffmpeg \
    tesseract-ocr tesseract-ocr-hin libgl1 libglib2.0-0 fonts-noto-core fonts-noto-extra \
    libtcmalloc-minimal4 numactl && touch /var/lib/pakka-ready
fi
