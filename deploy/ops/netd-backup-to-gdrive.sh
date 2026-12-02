#!/bin/bash
# Copy the latest NETD backup off the server with rclone (e.g. to Google Drive), verify it, keep ~60 days.
# Destinations: backup.remotes and backup.folder in config/country.yml, read from deploy/site.env (written by deploy.sh);
# each remote is defined in /root/.config/rclone/rclone.conf. Backups land in "<folder>/YYYY-MM-DD/" on each remote.
# No remotes: the backups stay on the server only (logged, not an error).
set -Eeuo pipefail
B=/var/backups/netd; LOG=/var/log/netd-backup.log; ENV=/opt/netd/deploy/site.env
trap 'echo "$(date -Is) upload FAILED (line $LINENO)" >>$LOG; exit 1' ERR
[ -r "$ENV" ] || { echo "$(date -Is) upload FAILED: $ENV missing (run deploy/deploy.sh)" >>$LOG; exit 1; }
. "$ENV"
FOLDER=$NETD_BACKUP_FOLDER
read -ra REMOTES <<< "${NETD_BACKUP_REMOTES:-}"
if [ ${#REMOTES[@]} -eq 0 ]; then echo "$(date -Is) upload skipped: no backup.remotes in country.yml" >>$LOG; exit 0; fi
SRC=$(readlink -f "$B/latest"); D=$(basename "$SRC")
for R in "${REMOTES[@]}"; do
  rclone copy "$SRC" "$R:$FOLDER/$D" --retries 5 --low-level-retries 20
  rclone check "$SRC" "$R:$FOLDER/$D" --one-way
  rclone delete "$R:$FOLDER" --min-age 60d
  rclone rmdirs "$R:$FOLDER" --leave-root
  echo "$(date -Is) upload OK $R:$FOLDER/$D" >>$LOG
done
