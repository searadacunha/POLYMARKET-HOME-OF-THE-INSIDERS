"""Redacts anything that looks like a secret before it leaves the runtime (email, GitHub, logs)."""
import re
PATTERNS = [r'gh[pousr]_[A-Za-z0-9]{20,}', r'github_pat_[A-Za-z0-9_]{20,}', r'sk-[A-Za-z0-9_-]{20,}', r'xox[baprs]-[A-Za-z0-9-]{10,}',
            r'AKIA[0-9A-Z]{16}', r'-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----',
            r'(?i)(api[_-]?key|secret|passphrase|password|token)\s*[=:]\s*["\']?[A-Za-z0-9_\-\.]{12,}',
            r'\b0x[0-9a-fA-F]{64}\b(?=\s*(?:#\s*)?priv)', r'ya29\.[A-Za-z0-9_\-]{20,}', r'1//[A-Za-z0-9_\-]{30,}']
def scrub(s):
    if not isinstance(s, str): return s
    for p in PATTERNS: s = re.sub(p, '[REDACTED]', s)
    return s
