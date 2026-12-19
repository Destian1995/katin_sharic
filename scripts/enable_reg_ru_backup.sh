#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ $# -ne 2 || ! $1 =~ ^[A-Za-z0-9_]+$ || ! $2 =~ ^[a-f0-9]{64}$ ]]; then
    echo "Usage: $0 DB_NAME RECIPIENTS_SHA256" >&2
    exit 2
fi

db_name=$1
recipient_hash=$2
scripts_dir=$(cd -- "$(dirname -- "$0")" && pwd)
backup_root="$HOME/private-backups"
backup_dir="$backup_root/katin-sharic"
repository="$backup_root/git-mirror"
client_config="$HOME/.katin-backup.cnf"
recipients="$HOME/.katin-backup-recipients.txt"
deploy_key="$HOME/.ssh/katin_backup_deploy"
known_hosts="$backup_root/github-known-hosts"
bin_dir="$backup_root/bin"
runner="$backup_root/run_db_backup.sh"
remote='git@github.com:Destian1995/bd_bakup_katin_sharic.git'

if [[ ! -f $deploy_key || ! -f $client_config || ! -d $backup_dir ]]; then
    echo 'Run prepare_reg_ru_backup.sh first.' >&2
    exit 2
fi

mkdir -p -- "$bin_dir"

# Pin GitHub's published Ed25519 host key in a dedicated known_hosts file.
# https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints
printf '%s\n' 'github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl' > "$known_hosts"
printf -v ssh_command 'ssh -F /dev/null -i %q -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=12 -o StrictHostKeyChecking=yes -o HostKeyAlgorithms=ssh-ed25519 -o HostKeyAlias=github.com -o UserKnownHostsFile=%q' "$deploy_key" "$known_hosts"

if ! GIT_SSH_COMMAND="$ssh_command" git ls-remote --exit-code "$remote" refs/heads/main > /dev/null; then
    # Shared hosting may block outgoing SSH on port 22.
    ssh_command+=' -o HostName=ssh.github.com -p 443'
    GIT_SSH_COMMAND="$ssh_command" git ls-remote --exit-code "$remote" refs/heads/main > /dev/null
fi

if [[ ! -d $repository/.git ]]; then
    GIT_SSH_COMMAND="$ssh_command" git clone --branch main "$remote" "$repository"
fi

if [[ $(git -C "$repository" remote get-url origin) != "$remote" ]]; then
    echo 'Unexpected origin in the existing backup clone.' >&2
    exit 2
fi

git -C "$repository" config core.sshCommand "$ssh_command"
git -C "$repository" config user.name 'Katin Sharic backup'
git -C "$repository" config user.email 'backup@localhost'
git -C "$repository" pull --ff-only origin main
chmod 700 -- "$repository"

# Verify the public encryption key once, then keep an independent local copy.
recipient_source="$repository/katin-backup-recipients.txt"
printf '%s  %s\n' "$recipient_hash" "$recipient_source" | sha256sum -c -
if [[ -e $recipients ]]; then
    printf '%s  %s\n' "$recipient_hash" "$recipients" | sha256sum -c -
else
    cp -- "$recipient_source" "$recipients"
    chmod 600 -- "$recipients"
fi

# Install a verified portable age binary in the hosting user's home directory.
if [[ ! -x $bin_dir/age ]] || [[ $("$bin_dir/age" --version) != v1.4.0 ]]; then
    case $(uname -m) in
        x86_64) age_arch=amd64; age_hash=63d2f666efd5456eff86c956449ecb322f2b6eb6c5a5af4714ebb318650867cd ;;
        aarch64) age_arch=arm64; age_hash=2d6f8a8c3eb30f365103993601a71fce71e57eeccf6a4c43c42192f899eab436 ;;
        *) echo 'Unsupported architecture for the portable age binary.' >&2; exit 2 ;;
    esac
    download=$(mktemp "$backup_root/.age-download.XXXXXX")
    temporary_binary=$(mktemp "$bin_dir/.age.XXXXXX")
    trap 'rm -f -- "$download" "$temporary_binary"' EXIT
    curl --fail --location --silent --show-error \
        "https://github.com/FiloSottile/age/releases/download/v1.4.0/age-v1.4.0-linux-${age_arch}.tar.gz" \
        --output "$download"
    printf '%s  %s\n' "$age_hash" "$download" | sha256sum -c -
    tar -xzOf "$download" age/age > "$temporary_binary"
    chmod 700 -- "$temporary_binary"
    mv -- "$temporary_binary" "$bin_dir/age"
    rm -f -- "$download"
    trap - EXIT
fi

export PATH="$bin_dir:$PATH"
age --version

# Upload the most recent local dump before enabling the recurring backup.
shopt -s nullglob
archives=("$backup_dir/${db_name}"-????????T??????Z.sql.gz)
if [[ ${#archives[@]} -eq 0 ]]; then
    echo 'No local database backup found.' >&2
    exit 1
fi
bash "$scripts_dir/upload_backup_git.sh" "${archives[${#archives[@]}-1]}" "$repository" "$recipients"

if command -v mariadb-dump >/dev/null; then
    dump_bin=$(command -v mariadb-dump)
else
    dump_bin=$(command -v mysqldump)
fi

temporary_runner=$(mktemp "$backup_root/.backup-runner.XXXXXX")
{
    printf '#!/usr/bin/env bash\nset -euo pipefail\n'
    printf 'export PATH=%q\n' "$PATH"
    printf 'export MYSQL_DUMP_BIN=%q\n' "$dump_bin"
    printf 'export BACKUP_GIT_DIR=%q\n' "$repository"
    printf 'export BACKUP_AGE_RECIPIENTS=%q\n' "$recipients"
    printf 'exec /bin/bash %q %q %q %q 30\n' "$scripts_dir/backup_mysql.sh" "$db_name" "$client_config" "$backup_dir"
} > "$temporary_runner"
chmod 700 -- "$temporary_runner"
mv -- "$temporary_runner" "$runner"

# Preserve existing scheduled jobs and install this job once.
cron_entry="0 3 * * * /bin/bash \"$runner\" >> \"$backup_root/backup.log\" 2>&1 # katin-sharic-db-backup"
if ! command -v crontab >/dev/null; then
    printf 'Add this job in the REG.RU CRON panel:\n%s\n' "$cron_entry"
    exit 1
fi

cron_file=$(mktemp "$backup_root/.cron.XXXXXX")
cron_errors=$(mktemp "$backup_root/.cron-errors.XXXXXX")
trap 'rm -f -- "$cron_file" "$cron_errors"' EXIT
if ! LC_ALL=C crontab -l > "$cron_file" 2> "$cron_errors"; then
    if ! grep -q 'no crontab for' "$cron_errors"; then
        cat -- "$cron_errors" >&2
        printf 'Add this job in the REG.RU CRON panel:\n%s\n' "$cron_entry"
        exit 1
    fi
fi

if grep -Fq '# katin-sharic-db-backup' "$cron_file"; then
    if ! grep -Fxq "$cron_entry" "$cron_file"; then
        echo 'A different Katin Sharic backup cron job already exists. Review it in the CRON panel.' >&2
        exit 1
    fi
else
    printf '\n%s\n' "$cron_entry" >> "$cron_file"
    if ! crontab "$cron_file"; then
        printf 'Add this job in the REG.RU CRON panel:\n%s\n' "$cron_entry"
        exit 1
    fi
fi

printf '\nGitHub backup configured. Daily CRON job:\n%s\n' "$cron_entry"
