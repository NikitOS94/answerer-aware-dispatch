#!/bin/bash
# One-time setup: copies the archiver to ~/gtfs-archive (outside Documents, so macOS lets launchd write there)
# and runs it every 60 s in the background, also after reboot.
# Stop: launchctl unload ~/Library/LaunchAgents/edu.zhuchkov.kcm-archive.plist
SRC="$(cd "$(dirname "$0")" && pwd)"
BASE="$HOME/gtfs-archive"
mkdir -p "$BASE" && cp "$SRC/archive_kcm.sh" "$BASE/" && chmod +x "$BASE/archive_kcm.sh"
P="$HOME/Library/LaunchAgents/edu.zhuchkov.kcm-archive.plist"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$P" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>edu.zhuchkov.kcm-archive</string>
<key>ProgramArguments</key><array><string>/bin/bash</string><string>$BASE/archive_kcm.sh</string></array>
<key>StartInterval</key><integer>60</integer>
<key>RunAtLoad</key><true/>
<key>StandardErrorPath</key><string>$BASE/launchd.err</string>
</dict></plist>
PL
launchctl unload "$P" 2>/dev/null; launchctl load "$P" && sleep 5 && ls "$BASE/data/"* 2>/dev/null | head -3 && echo "Archiving started. Data: $BASE/data"
