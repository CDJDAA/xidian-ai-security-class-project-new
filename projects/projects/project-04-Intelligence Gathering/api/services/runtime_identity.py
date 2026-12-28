"""Identity is captured at process import; disk changes indicate a restart."""
import hashlib
import os
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]

def fingerprint():
    digest = hashlib.sha256()
    for path in sorted((ROOT/'api').rglob('*.py')):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]

STARTED_AT = datetime.now(timezone.utc).isoformat()
REVISION = fingerprint()

def identity():
    return {'service':'project-04','root':str(ROOT),'pid':os.getpid(),
            'started_at':STARTED_AT,'revision':REVISION,'restart_required':fingerprint()!=REVISION}
