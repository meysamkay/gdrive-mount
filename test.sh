#!/bin/bash
set -eu
cd "$(dirname "$0")"
python - <<'PY'
import runpy,threading,io,tempfile,base64,hashlib
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from urllib.request import urlopen
from unittest.mock import Mock
g=runpy.run_path('gdrive')['connect'].__globals__
def browser(cmd,url,**kw):
    global params,worker
    params=parse_qs(urlsplit(url).query)
    assert 'secret' not in url
    target=params['redirect_uri'][0]+'?code=fake&state='+params['state'][0]
    worker=threading.Thread(target=lambda:urlopen(target,timeout=5).read())
    worker.start()
def exchange(url,data,**kwargs):
    verifier=parse_qs(data)[b'code_verifier'][0]
    assert base64.urlsafe_b64encode(hashlib.sha256(verifier).digest()).rstrip(b'=').decode()==params['code_challenge'][0]
    return io.BytesIO(b'{"access_token":"test","refresh_token":"test","expires_in":3600}')
g.update(run=browser,urlopen=exchange)
config=g['authorize']('123.apps.googleusercontent.com','example')
worker.join()
assert config['client_secret']=='example' and not any(k.startswith('RCLONE_') for k in g['env'])
with tempfile.TemporaryDirectory() as d:
    g.update(base=Path(d)/'cache',drives=Path(d)/'mount')
    g['profile']('work').mkdir(parents=True)
    (g['base']/'protected-id').write_text('a'*64)
    g['drive_identity']=lambda cfg:'a'*64
    try:g['check_identity']('work',{})
    except ValueError:pass
    else:raise AssertionError('Protected identity accepted')
    g['drive_identity']=lambda cfg:'b'*64
    assert g['check_identity']('work',{})=='b'*64
    (g['profile']('work')/'identity').write_text('c'*64)
    try:g['check_identity']('work',{})
    except ValueError:pass
    else:raise AssertionError('Wrong account accepted')
    try:g['cache_path']('work')
    except ValueError:pass
    else:raise AssertionError('Missing vault accepted')
    (g['profile']('work')/'identity').unlink()
    m=g['profile']('work')/'vfsMeta'
    m.mkdir()
    record=m/'metadata'
    for data in ['{}','invalid','{"Dirty":1}']:
        record.write_text(data)
        try:g['pending_uploads']('work')
        except ValueError:pass
        else:raise AssertionError
    record.write_text('{"Dirty":true}')
    assert g['pending_uploads']('work')==1
    record.write_text('{"Dirty":false}')
    assert g['pending_uploads']('work')==0
    target=g['drives']/'work'
    target.mkdir(parents=True)
    (target/'local').touch()
    for fn,name in [('profile','../bad'),('mount','work')]:
        try:g[fn](name)
        except ValueError:pass
        else:raise AssertionError
print('Mock browser, PKCE and mount guards passed')
PY
