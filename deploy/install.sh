#!/usr/bin/env bash
# Install the release privately. Routing is switched only after acceptance testing.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(id -u)" = 0
test -f web/dist/index.html
test -f server/main.py
root=/opt/zhengdao
test -x "$root/venv/bin/python"
"$root/venv/bin/python" -m pip check
getent passwd zhengdao >/dev/null || useradd --system --user-group --home-dir "$root" --shell /usr/sbin/nologin zhengdao
install -d -m 0755 "$root" "$root/releases"
install -d -m 0700 /etc/zhengdao /var/backups/zhengdao
if ! test -f /etc/zhengdao/app.env; then
  test "$(mysql -N -B -e "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='zhengdao_dagongren'")" = 0
  test "$(mysql -N -B -e "SELECT COUNT(*) FROM mysql.user WHERE user='zhengdao_game'")" = 0
  (
    umask 077
    dbpwd=$(openssl rand -hex 32)
    key=$(openssl rand -hex 48)
    cat >/etc/zhengdao/app.env <<SETTINGS
DB_NAME=zhengdao_dagongren
DB_USER=zhengdao_game
DB_SOCKET=/run/mysqld/mysqld.sock
DB_PASSWORD=$dbpwd
SESSION_KEY=$key
SETTINGS
    mysql <<SQL
CREATE DATABASE zhengdao_dagongren DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_unicode_ci;
CREATE USER 'zhengdao_game'@'localhost' IDENTIFIED BY '$dbpwd';
GRANT ALL ON \`zhengdao\\_dagongren\`.* TO 'zhengdao_game'@'localhost';
SQL
    client=$(mktemp /etc/zhengdao/init.XXXXXXXX)
    finish_init() {
      unlink "$client"
      mysql <<'GRANTS'
REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'zhengdao_game'@'localhost';
GRANT SELECT,INSERT,UPDATE,DELETE ON `zhengdao\_dagongren`.* TO 'zhengdao_game'@'localhost';
GRANTS
    }
    trap finish_init EXIT
    printf '[client]\nuser=zhengdao_game\npassword=%s\n' "$dbpwd" > "$client"
    for f in db/base.sql db/upgrade.sql; do
      mysql --defaults-file="$client" --binary-mode --local-infile=0 --default-character-set=utf8mb4 --protocol=socket --socket=/run/mysqld/mysqld.sock zhengdao_dagongren < "$f"
    done
  )
else
  bash deploy/backup.sh
fi
test "$(mysql -N -B zhengdao_dagongren -e 'SELECT COUNT(*) FROM training_zones')" -ge 6
test "$(mysql -N -B zhengdao_dagongren -e 'SELECT COUNT(*) FROM destinies')" -ge 6
mysql -N -B zhengdao_dagongren -e 'SELECT id,signin_days,max_energy FROM characters LIMIT 0; SELECT id FROM signin_logs LIMIT 0; SELECT character_id FROM v_growth_ledger LIMIT 0;'
dest="$root/releases/$(date -u +%Y%m%d-%H%M%S)"
test ! -e "$dest"
install -d -m 0755 "$dest"
cp -R server web db deploy "$dest/"
chown -R root:root "$dest"
chmod -R a+rX "$dest"
previous=$(readlink -f "$root/current" || true)
ln -sfn "$dest" "$root/current"
for unit in zhengdao.service zhengdao-backup.timer zhengdao-backup.service; do
  install -m 0644 "deploy/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable zhengdao.service
systemctl restart zhengdao.service
for i in {1..15}; do
  sleep 1
  if curl -fsS http://127.0.0.1:8326/api/health >/dev/null && curl -fsS http://127.0.0.1:8326/ >/dev/null; then
    systemctl enable --now zhengdao-backup.timer
    echo "Internal service ready at $dest"
    exit 0
  fi
done
if [[ $previous == /opt/zhengdao/releases/* && -d $previous ]]; then
  ln -sfn "$previous" "$root/current"
  systemctl restart zhengdao
fi
exit 1
