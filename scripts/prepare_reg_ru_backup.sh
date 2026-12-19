#!/usr/bin/env bash
set -euo pipefail
umask 077

scripts_dir=$(cd -- "$(dirname -- "$0")" && pwd)
project_dir=${1:-"$HOME/www/katin-sharic.ru"}
python_bin="$project_dir/venv/bin/python"
backup_dir="$HOME/private-backups/katin-sharic"
client_config="$HOME/.katin-backup.cnf"

if [[ ! -f $project_dir/balloon_shop/settings_prod.py || ! -x $python_bin ]]; then
    echo "Production settings or virtual environment not found in $project_dir" >&2
    exit 2
fi

mkdir -p -- "$backup_dir"
chmod 700 -- "$HOME/private-backups" "$backup_dir"
cd -- "$project_dir"

# Read the current server configuration without displaying credentials.
db_name=$("$python_bin" - "$client_config" <<'PY'
import os
import sys
from pathlib import Path
from balloon_shop.settings_prod import DATABASES

database = DATABASES['default']
if not database['ENGINE'].endswith('mysql'):
    raise SystemExit('The production database is not configured for MySQL.')


def quote_option(value):
    value = str(value).replace('\\', '\\\\').replace('"', '\\"')
    return '"' + value.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t') + '"'


config = Path(sys.argv[1])
if not config.exists():
    options = {
        'host': database.get('HOST') or 'localhost',
        'user': database['USER'],
        'password': database['PASSWORD'],
    }
    if database.get('PORT'):
        options['port'] = database['PORT']
    descriptor = os.open(config, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as file:
        file.write('[client]\n')
        for key, value in options.items():
            file.write(f'{key}={quote_option(value)}\n')

print(database['NAME'])
PY
)

if command -v mariadb-dump >/dev/null; then
    export MYSQL_DUMP_BIN=mariadb-dump
elif command -v mysqldump >/dev/null; then
    export MYSQL_DUMP_BIN=mysqldump
else
    echo 'MySQL/MariaDB dump client is unavailable.' >&2
    exit 2
fi

bash "$scripts_dir/backup_mysql.sh" "$db_name" "$client_config" "$backup_dir" 30

deployment_key="$HOME/.ssh/katin_backup_deploy"
mkdir -p -- "$HOME/.ssh"
chmod 700 -- "$HOME/.ssh"
if [[ ! -e $deployment_key && ! -e $deployment_key.pub ]]; then
    ssh-keygen -t ed25519 -f "$deployment_key" -C katin-db-backup -N '' >/dev/null
fi

printf '\nDatabase: %s\nLocal backups: %s\nBackup tools: %s\n' "$db_name" "$backup_dir" "$scripts_dir"
printf 'Server architecture: %s\n' "$(uname -m)"
if command -v age >/dev/null; then
    age --version
else
    echo 'age: not installed'
fi

printf '\nAdd the following PUBLIC SSH key to the private backup repository Deploy keys with write access:\n'
cat -- "$deployment_key.pub"
