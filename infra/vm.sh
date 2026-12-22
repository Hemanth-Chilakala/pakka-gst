#!/usr/bin/env bash
# Usage: infra/vm.sh up|down|status | run '<cmd>' | push <local> <remote> | pull <remote> <local>
# Project comes from your own gcloud config. Host details live in infra/ssh_config (not committed).
set -euo pipefail
cd "$(dirname "$0")/.."
VM=pakka-vm; ZONE=us-central1-a; CFG=infra/ssh_config
case "${1:-}" in
  up)     gcloud compute instances start $VM --zone $ZONE --quiet
          ip=$(gcloud compute instances describe $VM --zone $ZONE --format='value(networkInterfaces[0].accessConfigs[0].natIP)')
          sed -i "s/^  HostName .*/  HostName $ip/" $CFG; echo "up at $ip" ;;
  down)   gcloud compute instances stop $VM --zone $ZONE --quiet ;;
  status) gcloud compute instances describe $VM --zone $ZONE --format='value(status)' ;;
  run)    shift; ssh -F $CFG $VM "$@" ;;
  push)   scp -q -r -F $CFG "$2" "$VM:$3" ;;
  pull)   scp -q -r -F $CFG "$VM:$2" "$3" ;;
  *)      sed -n 2,3p "$0"; exit 2 ;;
esac
