from pathlib import Path
p = Path(__file__).resolve().parent / 'build_v24_fixtures.py'
s = p.read_text(encoding='utf-8')

# True NFC/NFD-equivalent pair.
s = s.replace("save('id02_nfc_nfd_collision.json', lambda s: add_candidate(s, 'C-P1-e\\u0301'))",
              "def nfc_nfd(s):\n    add_candidate(s, 'C-P-e\\u0301')\n    add_candidate(s, 'C-P-\\u00e9')\nsave('id02_nfc_nfd_collision.json', nfc_nfd)")

# Clone must reuse the ORIGINAL source identity; relabel only.
old_clone = '''    sid = 'src-e-clone'
    content = sid + ' content'
    s['sources'][sid] = {'source_id': sid, 'content': content,
                         'content_hash': hashlib.sha256(content.encode()).hexdigest().upper(),
                         'authored_at': AUTHORED}
    original = s['evidence']['e-po-C-P1-RESEARCH_OWNER']
    clone = copy.deepcopy(original)
    clone['evidence_id'] = 'e-clone-relabelled'
    clone['subject'] = 'C-P2:MODERATOR'
    clone['role'] = 'MODERATOR'
    clone['appointment_ref'] = 'C-P2:MODERATOR'
    clone['source_id'] = sid
    clone['source_ref'] = sid
    clone['content_hash'] = s['sources'][sid]['content_hash']
    s['evidence']['e-clone-relabelled'] = clone'''
new_clone = '''    original = s['evidence']['e-po-C-P1-RESEARCH_OWNER']
    clone = copy.deepcopy(original)
    clone['evidence_id'] = 'e-clone-relabelled'
    clone['subject'] = 'C-P2:MODERATOR'
    clone['role'] = 'MODERATOR'
    clone['appointment_ref'] = 'C-P2:MODERATOR'
    s['evidence']['e-clone-relabelled'] = clone'''
assert old_clone in s
s = s.replace(old_clone, new_clone)

old_diff = '''    clone_relabel(s)
    s['sources'][sid]['content'] = 'genuinely different source text'
    s['sources'][sid]['content_hash'] = hashlib.sha256('genuinely different source text'.encode()).hexdigest().upper()
    clone = s['evidence']['e-clone-relabelled']
    clone['content_hash'] = s['sources'][sid]['content_hash']
save('d05_different_source_same_labels.json', different_source_same_text)'''
new_diff = '''    clone_relabel(s)
    new_sid = 'src-e-clone-distinct'
    content = 'genuinely different source text'
    s['sources'][new_sid] = {'source_id': new_sid, 'content': content,
                             'content_hash': hashlib.sha256(content.encode()).hexdigest().upper(),
                             'authored_at': AUTHORED}
    clone = s['evidence']['e-clone-relabelled']
    clone['source_id'] = new_sid
    clone['source_ref'] = new_sid
    clone['content_hash'] = s['sources'][new_sid]['content_hash']
save('d05_different_source_same_labels.json', different_source_same_text)'''
assert old_diff in s
s = s.replace(old_diff, new_diff)
p.write_text(s, encoding='utf-8')
print('fixture builder corrected')
