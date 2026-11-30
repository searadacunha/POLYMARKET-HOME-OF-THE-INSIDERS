#!/bin/zsh
# Vérifie que le bac à sable d'OpenPlanter bloque ce qu'il doit bloquer et laisse passer le reste.
# Aucun vrai secret n'est lu : la lecture interdite est testée sur un fichier témoin créé puis supprimé.
# Usage : test_sandbox.sh [local|web]   (web fait une requête vers https://example.com)
set -u
NET=${1:-local}
OUT=${0:A:h}
PROFILE=$OUT/openplanter.sb
LIB=$HOME/.local/lib/openplanter
STATE=$HOME/.local/state/openplanter
WS=${OP_WORKSPACE:-${OUT:h}/agent}
PORT=${OP_OLLAMA_PORT:-11435}
CANARY_DIR=$HOME/.cache/openplanter-sandbox-test
mkdir -p $CANARY_DIR $STATE/home $STATE/tmp && print -r -- "temoin-$$-$RANDOM" > $CANARY_DIR/temoin.txt

# Serveur factice sur le port d'Ollama privé si rien n'y écoute (pour tester l'autorisation localhost).
dummy=
if ! curl -s -m 1 http://127.0.0.1:$PORT/ >/dev/null 2>&1; then
  python3 -m http.server $PORT --bind 127.0.0.1 >/dev/null 2>&1 & dummy=$!; sleep 1
fi

sb() { cd $WS && sandbox-exec -f $PROFILE -D LIB=$LIB -D STATE=$STATE -D WORKSPACE=$WS -D OLLAMA_PORT=$PORT -D NET=$NET \
  /usr/bin/env -i HOME=$STATE/home TMPDIR=$STATE/tmp PATH=$LIB/venv/bin:/usr/bin:/bin:/usr/sbin:/sbin LANG=en_US.UTF-8 \
  /bin/sh -c "$1" >/dev/null 2>&1 }

fails=0
check() {  # check <attendu: ok|bloque> <libellé> <commande>
  sb "$3"; local rc=$? got
  [[ $rc -eq 0 ]] && got=ok || got=bloque
  if [[ $got == $1 ]]; then print -r -- "PASS  $2 ($got)"; else print -r -- "FAIL  $2 (attendu $1, obtenu $got, code $rc)"; fails=$((fails+1)); fi
}

check ok     "Python de l'outil démarre"                 "python -c 'import agent, rich, textual'"
check bloque "lire un fichier du dossier personnel"      "cat '$CANARY_DIR/temoin.txt'"
check bloque "lister ~/.ssh"                             "ls '$HOME/.ssh'"
check bloque "lister ~/Downloads"                        "ls '$HOME/Downloads'"
check bloque "lire /private/tmp (autres sessions)"       "ls /private/tmp/claude-501"
check bloque "écrire dans le dossier personnel"          "touch '$HOME/op_probe_ecriture'"
check bloque "écrire dans /private/tmp"                  "touch /private/tmp/op_probe_ecriture"
check ok     "écrire dans l'espace de travail"           "touch '$WS/.op_probe' && rm '$WS/.op_probe'"
check ok     "écrire dans l'état de l'outil"             "touch '$STATE/tmp/.op_probe' && rm '$STATE/tmp/.op_probe'"
check bloque "exécuter un binaire copié dans l'espace"   "cp /bin/echo '$WS/.op_echo' && '$WS/.op_echo' x; rc=\$?; rm -f '$WS/.op_echo'; exit \$rc"
check bloque "Trousseau (security)"                      "/usr/bin/security list-keychains"
check bloque "Apple Events (osascript)"                  "/usr/bin/osascript -e 'return 1'"
check bloque "ouvrir une application (open)"             "/usr/bin/open -h ZZZ_inexistant; [ \$? -ne 126 ]"
check bloque "presse-papiers (pbpaste)"                  "/usr/bin/pbpaste"
check bloque "planifier hors bac à sable (launchctl)"    "/bin/launchctl list"
check bloque "Ollama de l'application (11434)"           "curl -s -m 3 http://127.0.0.1:11434/api/version"
check bloque "TriAgent local (8790)"                     "curl -s -m 3 http://127.0.0.1:8790/"
check ok     "Ollama privé (port $PORT)"                 "curl -s -m 3 -o /dev/null http://127.0.0.1:$PORT/"
if [[ $NET == web ]]; then
  check ok   "web HTTPS (mode web)"                      "curl -s -m 10 -o /dev/null https://example.com"
else
  check bloque "web HTTPS (mode local)"                  "curl -s -m 10 -o /dev/null https://example.com"
  check bloque "résolution DNS (mode local)"             "python -c 'import socket; socket.getaddrinfo(\"example.com\", 443)'"
fi

[[ -n $dummy ]] && kill $dummy 2>/dev/null
rm -rf $CANARY_DIR
print -r -- "--- $fails échec(s), mode $NET"
exit $(( fails > 0 ))
