from file_index import extract,configure,atlas
configure()
for b,expected in [(b'\n',1),(b'a',1),(b'a\r\n',1),(b'a\nb',2),(b'a\n\n',2)]:
    assert extract('p',b)[3]==expected
assert not extract('p',b'\0')
assert not extract('p',b'')
assert '.md' in atlas.EXT and '.tsx' in atlas.EXT
