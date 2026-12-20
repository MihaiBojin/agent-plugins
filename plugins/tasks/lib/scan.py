"""Lines that must not leave this machine: secrets, personal paths and private network addresses."""

from pathlib import Path
import re

PATTERNS = [(re.compile(pattern), reason) for pattern, reason in (
    (r'-----BEGIN [A-Z ]*PRIVATE KEY-----', 'a private key'),
    (r'\b(?:postgres|postgresql|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s/:@]+:[^\s/@]+@',
     'a connection string with a password'),
    (r'\bgh[pousr]_[A-Za-z0-9]{36}\b', 'a GitHub token'),
    (r'\bgithub_pat_[A-Za-z0-9_]{22,}', 'a GitHub fine-grained token'),
    (r'\bglpat-[A-Za-z0-9_-]{20,}', 'a GitLab token'),
    (r'\bAKIA[0-9A-Z]{16}\b', 'an AWS access key id'),
    (r'\bxox[baprs]-[A-Za-z0-9-]{10,}', 'a Slack token'),
    (r'\bsk-ant-[A-Za-z0-9_-]{20,}', 'an Anthropic API key'),
    (r'\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}', 'an API key'),
    (r'\bAIza[0-9A-Za-z_-]{35}\b', 'a Google API key'),
    (r'\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.', 'a JSON web token'),
    (r'(?:/Users|/home)/[^/\s]+|\b[A-Za-z]:\\Users\\[^\\\s]+', 'a home directory path'),
    (r'\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b', 'a private IP address'),
)]


def findings(text, home=None):
    """Each line that matches, as {'line', 'reason', 'text'}: the first reason, and every match masked."""
    home = str(home or Path.home())
    # The home directory itself, wherever it is: /root or /var/home/me match no pattern above.
    patterns = PATTERNS + [(re.compile(re.escape(home)), 'your home directory')] if len(home) > 1 else PATTERNS
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        reasons = [reason for pattern, reason in patterns if pattern.search(line)]
        if reasons:
            for pattern, _ in patterns:
                line = pattern.sub('***', line)
            found.append({'line': number, 'reason': reasons[0], 'text': line})
    return found
