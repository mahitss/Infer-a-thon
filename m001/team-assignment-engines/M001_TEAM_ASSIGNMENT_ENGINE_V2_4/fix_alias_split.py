from pathlib import Path
p = Path(__file__).resolve().parent / 'build_v24_fixtures.py'
s = p.read_text(encoding='utf-8')
old = "save('id07_alias_split_requires_approval.json', alias_split)"
new = '''def alias_split_no_approval(s):
    alias_split(s)
    s['combination_approvals'] = []
save('id07_alias_split_requires_approval.json', alias_split_no_approval)'''
assert old in s
p.write_text(s.replace(old, new), encoding='utf-8')
print('alias-split fixture now removes combination approval')
