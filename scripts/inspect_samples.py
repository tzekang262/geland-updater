"""Read-only sample inspection. Outputs hashes/profiles, never game resources."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from geland.core import atomic_json, file_hash, require, validate_ipf
from geland.ipf import raw_name, language_set


def inspect(workspace, game, output):
    report = {"game": {}, "samples": {}, "warnings": [], "production_ready": False}
    for executable in ("release/ge.exe", "ge.exe"):
        p = game / executable
        if p.exists():
            report["game"][executable] = {"sha256": file_hash(p), "size": p.stat().st_size}
    for filename in ("dictionary.ipf", "dictionary00000.ipf", "ui00041.ipf"):
        p = game / "ge" / filename
        if p.exists():
            with zipfile.ZipFile(p) as z:
                report["game"]["ge/" + filename] = {"sha256": file_hash(p), "size": p.stat().st_size, "entries": len(z.infolist()), "encrypted": any(i.flag_bits & 1 for i in z.infolist())}
    current = workspace / "dictionary.ipf"
    archival = workspace / "dictionary_20261202GEland1.ipf"
    require(file_hash(current) == file_hash(archival), "正式 IPF 與日期備存不一致")
    rules = {}
    with zipfile.ZipFile(current) as z:
        for info in z.infolist():
            require(not info.flag_bits & 1, "正式字典含未支援加密")
            data = z.read(info)
            name = raw_name(info)
            kind = "dictionary-source" if b"<TextSource " in data else "dictionary-text" if b"<Dictionary>" in data[:1024] and b"<Text ClassID=" in data else "immutable"
            rule = {"kind": kind, "max_size": max(len(data) * 2, 65536)}
            if kind == "immutable":
                rule["immutable_sha256"] = hashlib.sha256(data).hexdigest()
            elif kind == "dictionary-source":
                rule["language_set_sha256"] = language_set(data)
            rules[name] = rule
    profile = {"format": "ge-obfuscated-zip-v1", "entries": rules, "reviewed_sample_sha256": file_hash(current)}
    component = {"name": "文字漢化", "target": "ge/dictionary.ipf", "ipf_profile": profile}
    report["samples"]["20261202GEland1"] = {"sha256": file_hash(current), "size": current.stat().st_size, "resources": validate_ipf(current.read_bytes(), component), "archival_identical": True}
    original = workspace / "原文/dictionary.ipf"
    if original.exists():
        with zipfile.ZipFile(original) as z:
            chinese = False
            for info in z.infolist():
                if info.flag_bits & 1:
                    continue
                data = z.read(info)
                if b'<Text ClassID=' in data[:1024]:
                    chinese = any('\u4e00' <= ch <= '\u9fff' for ch in data.decode("utf-8", errors="replace")[:200000])
            report["samples"]["original-folder-dictionary"] = {"sha256": file_hash(original), "contains_chinese_text": chinese, "approved_as_original": False}
            if chinese:
                report["warnings"].append("原文/dictionary.ipf 含中文譯文，不可當作原廠英文備份。")
    report["warnings"].extend(["遊戲仍在執行中；未寫入任何遊戲檔案。", "世界地圖為加密 IPF，尚未完成內容驗證；發布與安裝會阻擋。", "原廠英文還原來源尚未確認；未建立正式可安裝版本清單。", "資源檔名為 GE 特殊編碼，驗證其原始位元組；從不解出至磁碟。"])
    output.mkdir(parents=True, exist_ok=True)
    atomic_json(output / "sample-inspection.json", report)
    atomic_json(output / "text-component-reviewed.json", component)
    print(json.dumps({"text_validated": True, "resources": len(rules), "original_approved": False, "map_content_validated": False, "output": str(output)}, ensure_ascii=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workspace", type=Path, required=True); p.add_argument("--game", type=Path, required=True); p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(); inspect(args.workspace, args.game, args.output)
