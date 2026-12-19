#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ $# -lt 3 || $# -gt 4 ]]; then
    echo "Usage: $0 DB_NAME CLIENT_CONFIG BACKUP_DIR [RETENTION_DAYS]" >&2
    exit 2
fi

db_name=$1
client_config=$2
backup_dir=$3
retention_days=${4:-30}
dump_bin=${MYSQL_DUMP_BIN:-mysqldump}

if [[ ! $db_name =~ ^[A-Za-z0-9_]+$ || ! $retention_days =~ ^[1-9][0-9]*$ ]]; then
    echo 'Invalid database name or retention period.' >&2
    exit 2
fi

if [[ ! -f $client_config || ! -r $client_config ]]; then
    echo 'Cannot read the MySQL client configuration file.' >&2
    exit 2
fi

mkdir -p -- "$backup_dir"
exec 9>"$backup_dir/.${db_name}.lock"
if ! flock -n 9; then
    echo 'A backup for this database is already running.' >&2
    exit 1
fi

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
archive="$backup_dir/${db_name}-${timestamp}.sql.gz"
temporary=$(mktemp "$backup_dir/.${db_name}-${timestamp}.XXXXXX")
trap 'rm -f -- "$temporary"' EXIT

# MySQL and MariaDB use different options for GTID handling.
dump_options=(--single-transaction --quick --skip-lock-tables --skip-add-locks
    --no-tablespaces --hex-blob --default-character-set=utf8mb4
    --triggers --routines --events)
client_version=$("$dump_bin" --version)
if [[ $client_version != *MariaDB* ]]; then
    dump_options+=(--set-gtid-purged=OFF)
fi

"$dump_bin" --defaults-file="$client_config" "${dump_options[@]}" "$db_name" | gzip -c > "$temporary"
gzip -t -- "$temporary"
mv -- "$temporary" "$archive"

# Remove old copies only after a new archive has passed the integrity check.
find "$backup_dir" -maxdepth 1 -type f -name "${db_name}-????????T??????Z.sql.gz" \
    -mmin "+$((retention_days * 1440))" -delete

printf 'Local backup completed: %s\n' "$archive"

if [[ -n ${BACKUP_GIT_DIR:-} || -n ${BACKUP_AGE_RECIPIENTS:-} ]]; then
    bash "$(dirname -- "$0")/upload_backup_git.sh" \
        "$archive" "${BACKUP_GIT_DIR:-}" "${BACKUP_AGE_RECIPIENTS:-}"
fi
