#!/bin/zsh
# Installe OpenPlanter (agent CLI Python) dans un environnement isolé, épinglé sur le commit relu.
# Usage : install_openplanter.sh [dossier_source_clone]
# Sans argument : clone le dépôt officiel au commit épinglé (sous le garde-fou disque).
set -euo pipefail

PIN=81d75620ff50a69f576bc19a8bb17738e952387a   # relu le 12/11/2026 (v0.1.1, 05/03/2026)
LIB=$HOME/.local/lib/openplanter
CONF=$HOME/.config/openplanter
PY=/opt/homebrew/bin/python3.12
GUARD=(python3 $HOME/.local/lib/disk-guard/diskguard.py)

src=${1:-}
if [[ -z $src ]]; then
  src=$(mktemp -d)/op
  $GUARD run --need 0.1G --label 'openplanter clone' -- git clone -q https://github.com/ShinMegamiBoson/OpenPlanter.git $src
  git -C $src checkout -q $PIN
fi
[[ $(git -C $src rev-parse HEAD) == $PIN ]] || { echo "Commit inattendu dans $src (attendu $PIN)" >&2; exit 1 }

# Copie propre AVANT la construction (setuptools écrit build/ et *.egg-info dans le dossier qu'il construit).
rm -rf $LIB/src.new && cp -R $src $LIB/src.new

# Environnement Python séparé (rien dans le Python système ni dans Claude Code). Sans cache uv : pas de doublons sur le disque.
if [[ ! -x $LIB/venv/bin/python ]]; then uv venv -q --python $PY $LIB/venv; fi
$GUARD run --need 0.1G --label 'openplanter venv' -- \
  uv pip install -q --no-cache --python $LIB/venv/bin/python "${src}[textual]" pytest

# Source figée en lecture seule (scripts/ et wiki/ d'origine, tests).
if [[ -d $LIB/src ]]; then chmod -R u+w $LIB/src; rm -rf $LIB/src; fi
mv $LIB/src.new $LIB/src && chmod -R a-w $LIB/src
uv pip freeze --python $LIB/venv/bin/python > $CONF/requirements.lock
echo "OK : $(uv pip show --python $LIB/venv/bin/python openplanter-agent | grep -E '^(Name|Version)' | tr '\n' ' ')"
echo "Verrou des versions : $CONF/requirements.lock"
