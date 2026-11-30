"""Generates the 13 POLYMARKET_* n8n workflows (+1 manual self-test). n8n only relays to the local runtime (no code nodes, no shell)."""
import json, uuid, pathlib
OUT = pathlib.Path(__file__).parent
BASE = 'http://127.0.0.1:8798'
CRED_RT = {'httpHeaderAuth': {'id': 'pmiRuntimeToken1', 'name': 'POLYMARKET runtime token (local)'}}
CRED_GM = {'gmailOAuth2': {'id': 'gmailOAuthSolana1', 'name': 'Gmail OAuth2 — searadacunha@gmail.com (à autoriser)'}}
SETTINGS = {'executionOrder': 'v1', 'saveDataErrorExecution': 'all', 'saveDataSuccessExecution': 'none', 'saveManualExecutions': False,
            'saveExecutionProgress': False, 'timezone': 'Europe/Lisbon', 'executionTimeout': 300, 'callerPolicy': 'workflowsFromSameOwner'}
def nid(): return str(uuid.uuid4())
def http(name, method, path, pos, body=None, timeout=60000):
    p = {'method': method, 'url': BASE + path, 'authentication': 'genericCredentialType', 'genericAuthType': 'httpHeaderAuth',
         'options': {'timeout': timeout}}
    if body is not None: p.update({'sendBody': True, 'specifyBody': 'json', 'jsonBody': body})
    return {'parameters': p, 'name': name, 'type': 'n8n-nodes-base.httpRequest', 'typeVersion': 4.2, 'position': pos, 'credentials': CRED_RT, 'id': nid(),
            'retryOnFail': True, 'maxTries': 3, 'waitBetweenTries': 5000}
def sched(name, rule, pos): return {'parameters': {'rule': {'interval': [rule]}}, 'name': name, 'type': 'n8n-nodes-base.scheduleTrigger', 'typeVersion': 1.2, 'position': pos, 'id': nid()}
def manual(pos): return {'parameters': {}, 'name': 'Test manuel', 'type': 'n8n-nodes-base.manualTrigger', 'typeVersion': 1, 'position': pos, 'id': nid()}
def note(text, pos): return {'parameters': {'content': text, 'height': 260, 'width': 520}, 'name': 'Note', 'type': 'n8n-nodes-base.stickyNote', 'typeVersion': 1, 'position': pos, 'id': nid()}
MODULES = [
 ('PMIMasterOrch001', 'POLYMARKET_MASTER_ORCHESTRATOR', {'field': 'minutes', 'minutesInterval': 2}, 'Toutes les 2 min : exécute la file de MISSIONS (validées), puis DAILY_REPORT (07:00) et WEEKLY/STORAGE_REPORT (lundi 08:00).'),
 ('PMIMarketDisc001', 'POLYMARKET_MARKET_DISCOVERY', {'field': 'minutes', 'minutesInterval': 15}, 'Toutes les 15 min : Gamma events/keyset, classification d\'asymétrie, liste de surveillance (40 marchés).'),
 ('PMILiveMonitor01', 'POLYMARKET_LIVE_MONITOR', {'field': 'seconds', 'secondsInterval': 60}, 'Toutes les 60 s : Data API v2 trades (20 conditions/appel, checkpoint), features point-in-time, alertes dédupliquées.'),
 ('PMIExtResearch01', 'POLYMARKET_EXTERNAL_RESEARCH', {'field': 'hours', 'hoursInterval': 6}, 'Toutes les 6 h : Google News RSS (en/fr/pt/es), arXiv, GitHub, Hacker News. Références seulement ; textes jamais exécutés.'),
 ('PMIReplication01', 'POLYMARKET_REPLICATION_ENGINE', {'field': 'hours', 'hoursInterval': 6}, 'Toutes les 6 h : reconstruction des positions des wallets des alertes récentes. Cas externes : via MISSION replication.case.'),
 ('PMIWalletForen01', 'POLYMARKET_WALLET_FORENSICS', {'field': 'minutes', 'minutesInterval': 30}, 'Toutes les 30 min : financement Polygon (logs pUSD/USDC, 72 h avant l\'entrée) des wallets alertés, 3 max par passage.'),
 ('PMIFeatureEng001', 'POLYMARKET_FEATURE_ENGINE', {'field': 'hours', 'hoursInterval': 1}, 'Toutes les heures : audit automatique des fuites temporelles (avec contrôle positif).'),
 ('PMIBacktestEng01', 'POLYMARKET_BACKTEST_ENGINE', {'field': 'hours', 'hoursInterval': 24, 'triggerAtHour': 3}, 'Quotidien 03:00 : backtest chronologique sur marchés résolus, baselines.'),
 ('PMIProspValid001', 'POLYMARKET_PROSPECTIVE_VALIDATION', {'field': 'hours', 'hoursInterval': 1}, 'Toutes les heures : résolutions, paper trading (journal append-only chaîné).'),
 ('PMIGithubSync001', 'POLYMARKET_GITHUB_SYNC', {'field': 'minutes', 'minutesInterval': 30}, 'Toutes les 30 min : demande de synchronisation (job launchd com.benjamin.polymarket-insider-ghsync, branche dédiée).'),
 ('PMIStorageCln001', 'POLYMARKET_STORAGE_CLEANUP', {'field': 'hours', 'hoursInterval': 24, 'triggerAtHour': 4}, 'Quotidien 04:00 (+ après chaque mission) : purge tmp, export Parquet ZSTD vérifié, CHECKPOINT.'),
 ('PMIHealthCheck01', 'POLYMARKET_HEALTHCHECK', {'field': 'minutes', 'minutesInterval': 15}, 'Toutes les 15 min : disque, API, outbox bloquée, taux d\'erreurs → ERROR (1/jour/code).'),
]
def module_wf(wid, name, rule, desc):
    mod = name.replace('POLYMARKET_', '')
    s = sched('Planification', rule, [0, 0]); m = manual([0, 200])
    h = http(f'Runtime: {mod}', 'POST', f'/module/{mod}', [260, 100], body='={}', timeout=30000)
    n = note(f'## {name}\n{desc}\n\nn8n relaie seulement vers le runtime local 127.0.0.1:8798 (Python, sans IA). Aucun lien avec les workflows Solana.', [-40, -320])
    return {'id': wid, 'name': name, 'active': False, 'nodes': [s, m, h, n], 'settings': SETTINGS, 'pinData': {}, 'tags': [],
            'connections': {s['name']: {'main': [[{'node': h['name'], 'type': 'main', 'index': 0}]]}, m['name']: {'main': [[{'node': h['name'], 'type': 'main', 'index': 0}]]}}}
def gmail_bridge():
    trig = {'parameters': {'pollTimes': {'item': [{'mode': 'everyX', 'value': 5, 'unit': 'minutes'}]}, 'simple': False,
                           'filters': {'q': 'subject:"[POLYMARKET-N8N] MISSION" from:searadacunha@gmail.com in:sent newer_than:7d', 'includeSpamTrash': False}, 'options': {}},
            'name': 'Gmail: nouvelles MISSION', 'type': 'n8n-nodes-base.gmailTrigger', 'typeVersion': 1.2, 'position': [0, 0], 'credentials': CRED_GM, 'id': nid()}
    ing = http('Runtime: ingest MISSION (provenance + schéma + chaîne)', 'POST', '/ingest', [280, 0], body='={{ JSON.stringify($json) }}')
    s = sched('Toutes les 5 min (outbox)', {'field': 'minutes', 'minutesInterval': 5}, [0, 260]); man = manual([0, 460])
    rd = http('Runtime: lire outbox', 'GET', '/outbox?limit=10', [280, 300])
    sp = {'parameters': {'fieldToSplitOut': 'messages', 'options': {}}, 'name': 'Un item par message', 'type': 'n8n-nodes-base.splitOut', 'typeVersion': 1, 'position': [520, 300], 'id': nid()}
    gm = {'parameters': {'resource': 'message', 'operation': 'send', 'sendTo': '={{ $json.to }}', 'subject': '={{ $json.subject }}', 'emailType': 'text',
                         'message': '={{ $json.body }}', 'options': {'appendAttribution': False}},
          'name': 'Gmail: envoyer', 'type': 'n8n-nodes-base.gmail', 'typeVersion': 2.1, 'position': [760, 300], 'credentials': CRED_GM, 'id': nid(), 'onError': 'continueErrorOutput'}
    ok = http('Runtime: ack envoyé', 'POST', '/outbox/ack', [1000, 220], body="={{ JSON.stringify({ msg_id: $('Un item par message').item.json.msg_id, gmail_id: $json.id || null }) }}")
    er = http('Runtime: ack erreur', 'POST', '/outbox/ack', [1000, 400], body="={{ JSON.stringify({ msg_id: $('Un item par message').item.json.msg_id, error: ($json.error && ($json.error.message || JSON.stringify($json.error))) || 'gmail send error' }) }}")
    n = note('## POLYMARKET_GMAIL_BRIDGE\nRéception : Gmail Trigger (5 min) sur `[POLYMARKET-N8N] MISSION` envoyés par searadacunha@gmail.com (libellé SENT exigé par le runtime).\nEnvoi : outbox du runtime toutes les 5 min (RESULTS, VALIDATION, ALERT, ERROR, rapports).\nRequête Gmail distincte de Solana (SOLANA_AUDIT_TASK) : aucun recouvrement.', [-40, -320])
    conn = {trig['name']: {'main': [[{'node': ing['name'], 'type': 'main', 'index': 0}]]},
            s['name']: {'main': [[{'node': rd['name'], 'type': 'main', 'index': 0}]]}, man['name']: {'main': [[{'node': rd['name'], 'type': 'main', 'index': 0}]]},
            rd['name']: {'main': [[{'node': sp['name'], 'type': 'main', 'index': 0}]]}, sp['name']: {'main': [[{'node': gm['name'], 'type': 'main', 'index': 0}]]},
            gm['name']: {'main': [[{'node': ok['name'], 'type': 'main', 'index': 0}], [{'node': er['name'], 'type': 'main', 'index': 0}]]}}
    return {'id': 'PMIGmailBridge01', 'name': 'POLYMARKET_GMAIL_BRIDGE', 'active': False, 'nodes': [trig, ing, s, man, rd, sp, gm, ok, er, n],
            'connections': conn, 'settings': SETTINGS, 'pinData': {}, 'tags': []}
if __name__ == '__main__':
    wfs = [module_wf(*m) for m in MODULES]
    wfs.insert(9, gmail_bridge())
    for w in wfs: (OUT / f"{w['name']}.json").write_text(json.dumps(w, ensure_ascii=False, indent=1))
    (OUT / 'ALL_POLYMARKET_WORKFLOWS.json').write_text(json.dumps(wfs, ensure_ascii=False, indent=1))
    cred = [{'id': 'pmiRuntimeToken1', 'name': 'POLYMARKET runtime token (local)', 'type': 'httpHeaderAuth', 'data': {'name': 'X-PMI-Token', 'value': '__FILLED_AT_INSTALL_FROM_config/runtime_token__'}}]
    (OUT / 'credential_template.json').write_text(json.dumps(cred, indent=1))
    print(len(wfs), 'workflows:', [w['id'] + '=' + w['name'] for w in wfs])
