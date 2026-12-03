"""Wrap a verified CI binary to preserve its Chinese filename on GitHub."""
import argparse,hashlib,zipfile
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--directory',type=Path,required=True);p.add_argument('--version',required=True);a=p.parse_args()
 from geland.updater import version_key
 if not version_key(a.version):raise SystemExit('Invalid version')
 exe=a.directory/'GEland 漢化管理器.exe'
 if not exe.is_file() or exe.is_symlink():raise SystemExit('Verified CI executable required')
 archive=a.directory/('GElandManager-'+a.version+'.zip')
 with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as bundle:bundle.write(exe,exe.name)
 digest=lambda file:hashlib.sha256(file.read_bytes()).hexdigest()
 (a.directory/'SHA256SUMS.txt').write_text(digest(exe)+'  GEland.exe\n'+digest(archive)+'  '+archive.name+'\n',encoding='ascii')
 print(archive)

if __name__=='__main__':
 import sys
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
 main()
