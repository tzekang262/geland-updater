"""Verify decrypted official resources against reviewed translation; metadata only."""
import json
from pathlib import Path
import sys
import zipfile
import io
import xml.etree.ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from geland.core import atomic_json, require, sha256
from geland.ipf import raw_name, language_set


def xml_ids(data, tag):
    ids = set(); chinese = 0; sample = []
    for _, e in ET.iterparse(io.BytesIO(data), events=('end',)):
        if e.tag == tag:
            value = e.get('ClassID')
            require(value and value not in ids, 'Duplicate or missing official text ID')
            ids.add(value)
            text = e.get('Text', '')
            chinese += any('\u4e00' <= c <= '\u9fff' for c in text)
            if len(sample) < 3:
                sample.append({'id': value, 'text': text})
        e.clear()
    return ids, chinese, sample


def main():
    home = Path('runtime/original-inspection')
    report = json.loads((home / 'decryption-report.json').read_text('utf-8'))
    require(report['all_entries_verified'], 'Not all official resources passed CRC')
    with zipfile.ZipFile(home / 'official-resources.zip') as z:
        official = [z.read(i) for i in z.infolist()]
    with zipfile.ZipFile(r'C:\Users\KANG\Desktop\漢化\dictionary.ipf') as z:
        translation = [z.read(i) for i in z.infolist()]
    source = next(d for d in official if b'<TextSource ' in d)
    english = next(d for d in official if b'<Text ClassID=' in d[:1024])
    translated_source = next(d for d in translation if b'<TextSource ' in d)
    translated_text = next(d for d in translation if b'<Text ClassID=' in d[:1024])
    source_ids, _, _ = xml_ids(source, 'TextSource')
    english_ids, chinese, sample = xml_ids(english, 'Text')
    translated_ids, translated_chinese, _ = xml_ids(translated_text, 'Text')
    result = {'official_ipf_sha256': report['input_sha256'], 'all_six_resource_crcs_verified': len(report['entries']) == 6 and report['all_entries_verified'], 'source_text_ids': len(source_ids), 'english_text_ids': len(english_ids), 'translation_text_ids': len(translated_ids), 'all_id_sets_equal': source_ids == english_ids == translated_ids, 'official_text_entries_containing_cjk': chinese, 'translated_text_entries_containing_cjk': translated_chinese, 'source_resource_identical': source == translated_source, 'language_set_identical': language_set(source) == language_set(translated_source), 'official_english_examples': sample, 'original_dictionary00000_is_verified_source': True, 'copying_original_to_dictionary_ipf_in_game_tested': False, 'extracted_resource_zip_is_not_installable': True}
    require(result['all_six_resource_crcs_verified'] and result['all_id_sets_equal'] and result['language_set_identical'], 'Official verification failed')
    atomic_json('docs/samples/official-dictionary-verification.json', result)
    print(json.dumps(result, ensure_ascii=True))


if __name__ == '__main__': main()
