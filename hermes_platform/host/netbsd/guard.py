"""Read NetBSD authentication and NPF evidence without retaining peers or policy text."""
from __future__ import annotations

import ipaddress
import re
import stat
from collections import Counter
from pathlib import Path

_SSH = re.compile(
    r"^(?:[A-Z][a-z]{2}\s+\d{1,2} \d\d:\d\d:\d\d \S+ )?sshd(?:-session|-auth)?\[\d+\]: "
    r"(Failed|Accepted) \S+ for (?:invalid user )?\S+ from ([a-fA-F0-9.:]{2,45}) port \d+\b"
)
_HOOK = re.compile(r'ruleset\s+"blocklistd"')
_RULE_ID = re.compile(r'\s+# id="[^"]*"\s*$')


def accepted_after_failures(chunks: tuple[bytes, ...]) -> int:
    """Correlate only inside one bounded observation, even over a log rotation."""
    counts: Counter = Counter()
    suspicious = 0
    for chunk in chunks:
        for line in chunk.decode(errors="replace").splitlines():
            match = _SSH.match(line)
            if match is None:
                continue
            try:
                source = ipaddress.ip_address(match[2])
            except ValueError:
                continue
            if match[1] == "Failed":
                counts[source] += 1
            elif counts.pop(source, 0) >= 3:
                suspicious += 1
    return suspicious


def _policy(raw: str | None) -> list[str]:
    return [_RULE_ID.sub("", line.strip()) for line in (raw or "").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def policy_status(live: str | None, checked: str | None) -> dict:
    active, proposed = _policy(live), _policy(checked)
    return {
        "hook": any(_HOOK.fullmatch(rule) for rule in active) if active else None,
        "policy_match": active == proposed if active and proposed else None,
    }


def trusted_policy(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    return (stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
            and 0 < info.st_size <= 1 << 20)
