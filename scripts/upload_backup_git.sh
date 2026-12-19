#!/usr/bin/env bash
set -euo pipefail
umask 077
export GIT_TERMINAL_PROMPT=0

if [[ $# -ne 3 || -z ${2:-} || -z ${3:-} ]]; then
    echo "Usage: $0 ARCHIVE BACKUP_GIT_DIR AGE_RECIPIENTS_FILE" >&2
    exit 2
fi

archive=$(realpath -- "$1")
repository=$(realpath -- "$2")
recipients=$(realpath -- "$3")
archive_name=$(basename -- "$archive")

if [[ ! $archive_name =~ ^[A-Za-z0-9_]+-[0-9]{8}T[0-9]{6}Z\.sql\.gz$ || ! -f $archive ]]; then
    echo 'Expected a dated .sql.gz database backup.' >&2
    exit 2
fi

if [[ ! -r $recipients || ! -s $recipients || ! -d $repository/.git ]]; then
    echo 'A Git clone and a non-empty age recipients file are required.' >&2
    exit 2
fi

# Only allow the dedicated backup repository, for both fetch and push.
expected='Destian1995/bd_bakup_katin_sharic.git'
fetch_url=$(git -C "$repository" remote get-url --all origin)
push_url=$(git -C "$repository" remote get-url --push --all origin)
for url in "$fetch_url" "$push_url"; do
    case "$url" in
        "git@github-katin-backup:$expected"|"git@github.com:$expected"|"https://github.com/$expected") ;;
        *) echo 'Unexpected backup repository origin.' >&2; exit 2 ;;
    esac
done

exec 8>"$repository/.git/backup-upload.lock"
if ! flock -n 8; then
    echo 'A GitHub backup upload is already running.' >&2
    exit 1
fi

branch=$(git -C "$repository" branch --show-current)
worktree_status=$(git -C "$repository" status --porcelain)
if [[ $branch != main || -n $worktree_status ]]; then
    echo 'The backup clone must be on main with a clean working tree.' >&2
    exit 1
fi

git -C "$repository" fetch --no-tags origin
if git -C "$repository" show-ref --verify --quiet refs/remotes/origin/main; then
    git -C "$repository" merge --ff-only origin/main
fi

relative_path="backups/${archive_name}.age"
destination="$repository/$relative_path"

# A previous push can have failed after the encrypted archive was committed.
if [[ -f $destination ]]; then
    git -C "$repository" ls-files --error-unmatch -- "$relative_path" > /dev/null
else
    gzip -t -- "$archive"
    temporary=$(mktemp "$repository/.git/backup-upload.XXXXXX")
    trap 'rm -f -- "$temporary"' EXIT

    age --encrypt --recipients-file "$recipients" "$archive" > "$temporary"
    if [[ $(stat -c %s -- "$temporary") -gt $((100 * 1024 * 1024)) ]]; then
        echo 'The encrypted archive exceeds the GitHub 100 MiB file limit.' >&2
        exit 1
    fi

    mkdir -p -- "$repository/backups"
    mv -- "$temporary" "$destination"

    if ! git -C "$repository" add -- "$relative_path" ||
        ! git -C "$repository" commit -m "Encrypted database backup: $archive_name"; then
        git -C "$repository" rm --cached --ignore-unmatch -- "$relative_path" || true
        rm -f -- "$destination"
        exit 1
    fi
fi

# Preserve the local commit if the network is unavailable for retry later.
git -C "$repository" push origin HEAD:refs/heads/main
printf 'Encrypted GitHub backup uploaded: %s\n' "$relative_path"
