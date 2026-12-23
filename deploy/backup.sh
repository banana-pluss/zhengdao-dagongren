#!/usr/bin/env bash
set -euo pipefail
umask 077
dst=/var/backups/zhengdao
install -d -m 0700 "$dst"
file="$dst/game-$(date +%Y%m%d-%H%M%S).sql.gz"
mysqldump --single-transaction --quick --no-tablespaces --set-gtid-purged=OFF --default-character-set=utf8mb4 zhengdao_dagongren | gzip > "$file.part"
gzip -t "$file.part"
mv "$file.part" "$file"
find "$dst" -maxdepth 1 -name 'game-*.sql.gz' -type f -mtime +13 -delete
