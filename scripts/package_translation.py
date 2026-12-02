"""Package existing reviewed files without altering IPF or XLSX contents."""
import argparse
from pathlib import Path
import sys
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from geland.core import import_bundle, require, file_hash


def main():
    p = argparse.ArgumentParser(); p.add_argument('--source', type=Path, required=True); p.add_argument('--output', type=Path, required=True); p.add_argument('--version', required=True)
    a = p.parse_args()
    names = ['dictionary.ipf', 'dictionary_' + a.version + '.ipf', a.version + '_本次修改明細.xlsx']
    require(all((a.source / n).is_file() for n in names), '缺少正式封包必要檔案')
    require(file_hash(a.source / names[0]) == file_hash(a.source / names[1]), '兩份 IPF 不一致')
    require(not a.output.exists(), '輸出封包已存在，不覆寫')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(a.output, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in names: z.write(a.source / name, arcname=name)
    result = import_bundle(a.output)
    require(result['version'] == a.version, '產物版本辨識錯誤')
    print('Verified three-file package:', str(a.output), file_hash(a.output))


if __name__ == '__main__': main()
