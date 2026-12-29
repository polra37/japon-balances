#!/bin/bash
# sube la carpeta datos/ a la rama datos; reintenta si otro trabajo ha subido a la vez
set -e
git config user.name "github-actions[bot]"; git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
rm -rf /tmp/rama; git worktree prune
if git fetch -q origin datos 2>/dev/null; then git worktree add -q --detach /tmp/rama FETCH_HEAD; else git worktree add -q --detach /tmp/rama; (cd /tmp/rama; git checkout -q --orphan nueva_$RANDOM; git rm -rfq .); fi
mkdir -p /tmp/rama/datos; cp datos/*.parquet /tmp/rama/datos/; cd /tmp/rama; git add datos; git diff --cached --quiet && exit 0; git commit -qm "Datos $1"
for i in 1 2 3 4 5; do git push -q origin HEAD:refs/heads/datos && exit 0; sleep $((RANDOM % 10 + 3)); git fetch -q origin datos; git rebase -q FETCH_HEAD; done; exit 1
