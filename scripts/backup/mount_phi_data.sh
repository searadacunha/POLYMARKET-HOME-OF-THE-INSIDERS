#!/bin/bash
# Keep the research image attached: live data sits on it, and FAT32 cannot hold it directly (4 GiB per file, no links).
# Without it the link to the data dangles and the collector stops on an error, so it can never start an empty database elsewhere.
# An image can stay attached with its volume unmounted (seen 2026-11-17 after the disk lost read access): `hdiutil attach`
# then fails with "no mountable file system" on every run. Mount the volume, or detach that stale attachment and attach again.
IMAGE="/Volumes/VERBATIM HD/PHI-Data.sparsebundle"
# The disk is declared failing (see phi_backup.py QUARANTINE): attaching the image would write to it.
[ -e "${PHI_DISK_QUARANTINE:-$HOME/.config/phi-backup/DISK_QUARANTINE}" ] && exit 0
/sbin/mount | /usr/bin/grep -q ' on /Volumes/PHI-Data ' && exit 0
[ -d "$IMAGE" ] || exit 0
DEV=$(/usr/bin/hdiutil info | /usr/bin/awk -v img="$IMAGE" '
  /^image-path/ { sub(/^image-path *: */, ""); hit = ($0 == img) }
  hit && /^\/dev\/disk[0-9]+[ \t]/ && !dev { dev = $1 }
  /^=+$/ { hit = 0 }
  END { print dev }')
if [ -n "$DEV" ]; then
  VOL=$(/usr/sbin/diskutil list 2>/dev/null | /usr/bin/awk '/APFS Volume PHI-Data / { print $NF; exit }')  # on the synthesized container
  [ -n "$VOL" ] && /usr/sbin/diskutil mount "$VOL" >/dev/null 2>&1 && exit 0
  /usr/bin/hdiutil detach "$DEV" || exit 1  # nothing of it is mounted: detaching loses nothing
fi
exec /usr/bin/hdiutil attach -nobrowse -owners on "$IMAGE"
