import hashlib
from pathlib import Path
p = Path('dist/GElandManager.exe')
digest = hashlib.sha256(p.read_bytes()).hexdigest()
p.rename(p.with_name('GEland 漢化管理器.exe'))
Path('dist/SHA256SUMS.txt').write_text(digest + '  GEland 漢化管理器.exe\n', encoding='utf-8')
print(digest)
