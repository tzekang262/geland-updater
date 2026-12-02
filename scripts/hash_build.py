import hashlib
from pathlib import Path
p = Path('dist/GElandManager.exe')
digest = hashlib.sha256(p.read_bytes()).hexdigest()
Path('dist/SHA256SUMS.txt').write_text(digest + '  GElandManager.exe\n', encoding='ascii')
print(digest)
