import sqlite3, time
from fastapi.testclient import TestClient
import pytest
import app as module
from security import COOKIE

@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(module,'DB',tmp_path/'isolation.sqlite3')
    monkeypatch.setattr(module.sec,'MODE','demo')
    module.sec._buckets.clear()
    module.init()
    yield
    module.sec._buckets.clear()

def test_isolation(sandbox):
    a,b=TestClient(module.app),TestClient(module.app)
    assert a.get('/api/queue').status_code==401
    assert a.get('/api/session').json()['isolated']
    assert b.get('/api/session').status_code==200
    v=a.post('/api/visits',json={'pharmacy':True}).json()
    t=v['token']; path='/api/visits/'+t
    assert a.get('/api/queue').json()[0]['token']==t
    assert b.get('/api/queue').json()==[]
    assert b.get(path,headers={'X-Visit-Code':v['access_code']}).status_code==404
    assert b.post(path+'/transition',json={'action':'start'}).status_code==404
    assert b.get('/api/audit').json()==[]
    assert a.post(path+'/transition',json={'action':'start'}).status_code==200
    with module.db() as c: assert c.execute('SELECT secret FROM visits').fetchone()[0].startswith('sha256:')

def test_cookie_and_headers(sandbox):
    c=TestClient(module.app); r=c.get('/api/session')
    assert 'HttpOnly' in r.headers['set-cookie'] and 'SameSite=strict' in r.headers['set-cookie']
    assert r.headers['cache-control']=='no-store'
    assert r.headers['x-frame-options']=='DENY'
    assert "script-src 'self'" in r.headers['content-security-policy']
    assert c.post('/api/visits',json={},headers={'Origin':'https://evil.example'}).status_code==403
    assert c.post('/api/visits',json={'name':'not allowed'}).status_code==422
    assert 'not allowed' not in c.post('/api/visits',json={'name':'not allowed'}).text
    assert c.post('/api/visits',content='x'*9000).status_code==413
    c.cookies.clear(); c.cookies.set(COOKIE,'bad.signature.value')
    assert c.get('/api/queue').status_code==401

def test_rate_limit(sandbox):
    c=TestClient(module.app)
    for _ in range(30): assert c.get('/api/session').status_code==200
    r=c.get('/api/session'); assert r.status_code==429 and r.headers['retry-after']=='60'

def test_private_migration(sandbox, monkeypatch):
    monkeypatch.setattr(module.sec,'MODE','private')
    monkeypatch.setattr(module.sec,'STAFF','staff-test-key-not-for-release')
    monkeypatch.setattr(module.sec,'ADMIN','admin-test-key-not-for-release')
    with module.db() as db:
        db.execute("INSERT INTO visits(token,secret,created,updated,pharmacy) VALUES('CF-LEGACY','legacy-code',?,?,1)",(module.now(),module.now()))
    c=TestClient(module.app)
    assert c.get('/api/queue').status_code==401
    assert c.get('/api/queue',headers={'X-Demo-Key':module.sec.STAFF}).json()[0]['token']=='CF-LEGACY'
    assert c.get('/api/visits/CF-LEGACY',headers={'X-Visit-Code':'legacy-code'}).status_code==200
    monkeypatch.setattr(module.sec,'MODE','demo')
    c.get('/api/session')
    assert c.get('/api/queue').json()==[]

def test_purge(sandbox):
    c=TestClient(module.app); c.get('/api/session'); v=c.post('/api/visits',json={}).json()
    with module.db() as db: db.execute("UPDATE visits SET created='2000-01-01T00:00:00+00:00'")
    c.post('/api/visits',json={})
    assert c.get('/api/visits/'+v['token'],headers={'X-Visit-Code':v['access_code']}).status_code==404

def test_simulation_concurrency(sandbox):
    c=TestClient(module.app); c.get('/api/session')
    module.sec.simulation_slot.acquire()
    try: assert c.post('/api/simulate',json={}).status_code==429
    finally: module.sec.simulation_slot.release()

def test_actual_legacy_schema(tmp_path,monkeypatch):
    db=tmp_path/'old.sqlite3'
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE visits(id INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL, secret TEXT NOT NULL, stage INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'waiting', created TEXT NOT NULL, updated TEXT NOT NULL, pharmacy INTEGER NOT NULL)")
        c.execute("INSERT INTO visits(token,secret,created,updated,pharmacy) VALUES('CF-OLD','old-code',?,?,1)",(module.now(),module.now()))
    monkeypatch.setattr(module,'DB',db)
    module.init();module.init()
    with module.db() as c: assert c.execute('SELECT scope FROM visits').fetchone()[0]=='private'

def test_public_cookie(sandbox,monkeypatch):
    monkeypatch.setattr(module.sec,'PUBLIC',True)
    monkeypatch.setattr(module.sec,'ORIGIN','https://demo.example')
    c=TestClient(module.app,base_url='https://demo.example'); r=c.get('/api/session')
    assert 'Secure' in r.headers['set-cookie'] and r.headers['strict-transport-security']=='max-age=31536000'
    assert c.post('/api/visits',json={},headers={'Origin':'https://demo.example'}).status_code==200
    assert c.post('/api/visits',json={},headers={'Origin':'https://elsewhere.example'}).status_code==403

def test_session_expiry(sandbox,monkeypatch):
    c=TestClient(module.app); c.get('/api/session'); v=c.post('/api/visits',json={}).json()
    original=module.sec.time.time
    future=original()+module.sec.TTL+1
    monkeypatch.setattr(module.sec.time,'time',lambda:future)
    assert c.get('/api/queue').status_code==401
    assert c.get('/api/session').status_code==200
    assert c.get('/api/queue').json()==[]
