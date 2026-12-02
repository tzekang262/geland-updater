"""GE obfuscated ZIP resource validation; never extracts game resource names.

Profiles are generated from reviewed samples. Each entry is identified by the raw
CP437-decoded ZIP filename bytes, not by guessed human-readable paths. This module
does not decrypt encrypted resources, rewrite IPFs, or alter language settings.
"""
import hashlib
import io
import re
import struct
import zipfile
import xml.etree.ElementTree as ET
from .core import MAX_FILE, MAX_EXPANDED, SafetyError, require


def raw_name(info):
    return info.orig_filename.encode("utf-8" if info.flag_bits & 0x800 else "cp437").hex()


def language_set(data):
    match = re.search(rb"<LanguageSet\b[^>]*>.*?</LanguageSet>", data, re.DOTALL)
    require(match is not None and len(match[0]) < 65536, "字典缺少可驗證的 LanguageSet")
    return hashlib.sha256(match[0]).hexdigest()


def validate_ge_ipf(data, profile):
    require(0 < len(data) <= MAX_FILE, "IPF 大小不合法")
    rules = profile.get("entries", {})
    require(rules and profile.get("format") == "ge-obfuscated-zip-v1", "GE 資源驗證規則無效")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            require(len(infos) == len(rules), "GE IPF 資源數量不符")
            total = 0; seen = set(); results = {}; id_sets = {}
            for info in infos:
                name = raw_name(info)
                require(name in rules and name not in seen, "GE IPF 含未知或重複資源")
                seen.add(name)
                rule = rules[name]
                require(not info.flag_bits & 1, "加密 IPF 尚未完成內容驗證，停止發布與安裝")
                require(info.compress_type in (0, 8), "GE IPF 壓縮方式不符")
                require(info.file_size <= rule.get("max_size", MAX_FILE), "GE IPF 資源大小異常")
                total += info.file_size
                require(total <= MAX_EXPANDED and info.file_size <= max(info.compress_size, 1) * 1000, "GE IPF 解壓總量或壓縮比異常")
                # Validate local header agrees with central-directory metadata.
                h = data[info.header_offset:info.header_offset + 30]
                require(len(h) == 30 and h[:4] == b"PK\x03\x04", "GE IPF 本地標頭不完整")
                fields = struct.unpack("<IHHHHHIIIHH", h)
                require(fields[2] == info.flag_bits and fields[3] == info.compress_type, "GE IPF 標頭不一致")
                local_name = data[info.header_offset + 30:info.header_offset + 30 + fields[9]]
                require(local_name.hex() == name, "GE IPF 資源名稱標頭不一致")
                payload = z.read(info)  # Decompress and CRC-check every resource.
                digest = hashlib.sha256(payload).hexdigest()
                if rule.get("immutable_sha256"):
                    require(digest == rule["immutable_sha256"], "語系／聊天／ID 或其他受保護資源被修改")
                if rule.get("language_set_sha256"):
                    require(language_set(payload) == rule["language_set_sha256"], "字典 LanguageSet 被修改，可能導致聊天或 ID 亂碼")
                require(rule.get("kind") in ("immutable", "dictionary-source", "dictionary-text"), "未授權的 GE 資源類型")
                if rule.get("kind", "").startswith("dictionary-"):
                    require(payload.lstrip().startswith(b"<?xml") and b"<Dictionary>" in payload[:1024], "字典 XML 標頭無效")
                    require(re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", payload, re.I) is None, "字典不得含外部實體")
                    require(b"</Dictionary>" in payload[-1024:], "字典 XML 結尾不完整")
                    tag = "TextSource" if rule["kind"] == "dictionary-source" else "Text"
                    ids = set()
                    try:
                        for event, element in ET.iterparse(io.BytesIO(payload), events=("end",)):
                            if element.tag == tag:
                                identifier = element.get("ClassID")
                                require(identifier and identifier.isdigit() and identifier not in ids, "字典文字 ID 無效或重複")
                                ids.add(identifier)
                            element.clear()
                    except ET.ParseError as exc:
                        raise SafetyError("字典 XML 結構不完整") from exc
                    require(ids, "字典沒有任何文字 ID")
                    id_sets[rule["kind"]] = ids
                results[name] = {"sha256": digest, "size": len(payload), "crc32": f"{info.CRC:08x}"}
            if "dictionary-source" in id_sets and "dictionary-text" in id_sets:
                require(id_sets["dictionary-source"] == id_sets["dictionary-text"], "字典來源與安裝文字 ID 集合不同")
            return results
    except (zipfile.BadZipFile, RuntimeError, UnicodeError, struct.error) as exc:
        raise SafetyError("GE IPF 結構、名稱編碼或 CRC 不符") from exc
