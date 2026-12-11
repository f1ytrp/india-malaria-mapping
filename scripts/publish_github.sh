#!/usr/bin/env bash
# Run from a normal desktop terminal. Creates a PRIVATE GitHub repository.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$project_root"
local_only=false
if [[ "${1:-}" == --local-only ]]; then
    local_only=true
    shift
fi
repo_name="${1:-india-mosquito-mapping}"
if [[ ! "$repo_name" =~ ^[A-Za-z0-9._-]+$ ]]; then
    echo 'Use a repository name without an owner prefix or spaces.' >&2
    exit 1
fi
command -v git >/dev/null
command -v gh >/dev/null

if git rev-parse --show-toplevel >/dev/null 2>&1; then
    [[ "$(git rev-parse --show-toplevel)" == "$project_root" ]] || {
        echo 'This folder belongs to a different parent repository. Stopping.' >&2
        exit 1
    }
else
    git init -b main
    if [[ -f exports/sop-initial.bundle ]]; then
        git bundle verify exports/sop-initial.bundle
        git fetch exports/sop-initial.bundle main
        # A new repository has no user index to preserve. This leaves all files untouched.
        git reset --mixed FETCH_HEAD
    fi
fi

git var GIT_AUTHOR_IDENT >/dev/null
git var GIT_COMMITTER_IDENT >/dev/null
[[ "$(git branch --show-current)" == main ]] || {
    echo 'The current branch is not main. Stopping without renaming it.' >&2
    exit 1
}
git add --all -- .
if ! git diff --cached --quiet; then
    git commit -m 'Save reproducible mosquito mapping workspace'
fi
git rev-parse --verify HEAD >/dev/null
if [[ "$local_only" == true ]]; then
    git status --short
    git log -1 --oneline
    exit 0
fi

if ! gh auth status --hostname github.com >/dev/null 2>&1; then
    gh auth login --hostname github.com --git-protocol https --web
fi
gh auth setup-git --hostname github.com
owner="$(gh api user --jq .login)"
full_name="$owner/$repo_name"
echo "Publish private repository: $full_name"

if git remote get-url origin >/dev/null 2>&1; then
    remote_url="$(git remote get-url origin)"
    case "$remote_url" in
        "https://github.com/$full_name"|"https://github.com/$full_name.git"|"git@github.com:$full_name.git") ;;
        *) echo 'Origin points to a different repository. Stopping.' >&2; exit 1 ;;
    esac
    [[ "$(gh repo view "$full_name" --json isPrivate --jq .isPrivate)" == true ]] || {
        echo 'The existing repository is not private. Stopping.' >&2; exit 1
    }
    git push --set-upstream origin main
else
    # Do not adopt an unrelated repository with the same name.
    if gh repo view "$full_name" >/dev/null 2>&1; then
        echo "Repository $full_name already exists. Choose another name as the script argument." >&2
        exit 1
    fi
    gh repo create "$full_name" --private --source "$project_root" --remote origin --push \
        --description 'India mosquito-borne disease mapping: GIS workflows and reproducible malaria baseline'
fi
git status --short
gh repo view "$full_name" --json url,isPrivate --jq '{url: .url, private: .isPrivate}'
