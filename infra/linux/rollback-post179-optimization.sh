#!/bin/bash
# Restore the retained PR179 VPS pins; never starts a financial worker.
set -euo pipefail
[[ ${EUID} == 0 ]] || { echo 'Root operator required'; exit 1; }
[[ -e /etc/ea-cloud/acceptance/XAUUSD.STOP && -e /etc/ea-cloud/acceptance/XAUUSD.CLEANUP_STOP ]] || { echo 'Rollback held: preserve both execution stops first'; exit 1; }
[[ -z $(systemctl list-units 'ea-engine-worker@*.service' --state=active --no-legend) ]] || { echo 'Rollback held: use authenticated Stop for active owners first'; exit 1; }
if systemctl is-active --quiet ea-copy-engine; then echo 'Rollback held: active copier must be stopped by its owner workflow'; exit 1; fi
if [[ ${1:-} != --apply ]]; then echo 'Dry run: remove only post179 service overrides, restore prior observer, restart gateway and intent controllers. SDK/copier remain stopped.'; exit 0; fi
rm -f /etc/systemd/system/ea-copy-engine.service.d/80-atomic-profile.conf
rm -f /etc/systemd/system/ea-engine-worker@.service.d/zzzzzzzzz-post179-profile.conf
rm -f /etc/systemd/system/ea-engine-gateway.service.d/zzzz-post179-atomic.conf
rm -f /etc/systemd/system/ea-bot-session-controller.service.d/zzzzzzzzz-terminal-handoff.conf
rm -f /etc/systemd/system/ea-bot-stop-controller.service.d/zzzzzzzzz-terminal-handoff.conf
cp /root/ea-demo-acceptance/watch-current.before-post179-profile.py /root/ea-demo-acceptance/watch-current.py
systemctl daemon-reload
systemctl restart ea-engine-gateway ea-bot-session-controller ea-bot-stop-controller
echo 'Retained PR179 service pins restored; no account, credentials, journals or execution grants changed.'
