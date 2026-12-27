import os,tempfile
from pathlib import Path
os.environ['OMP_NUM_THREADS']='1'
os.environ['OPENBLAS_NUM_THREADS']='1'
import pytest
from fastapi.testclient import TestClient
import app as module
from engine import simulate, scenario, optimize,forecast
@pytest.fixture(scope='module')
def client():
    module.sec.MODE='private'
    module.sec.STAFF='test-only-staff-key-123456789'
    module.sec.ADMIN='test-only-admin-key-123456789'
    module.sec._buckets.clear()
    with tempfile.TemporaryDirectory() as tmp:
        module.DB=Path(tmp)/'test.sqlite3'
        with TestClient(module.app) as c: yield c
staff={'X-Demo-Key':'test-only-staff-key-123456789'}; admin={'X-Demo-Key':'test-only-admin-key-123456789'}
def test_health(client): assert client.get('/api/health').json()['status']=='ok'
def test_ui(client): assert 'CareFlow' in client.get('/').text and client.get('/static/app.js').status_code==200
def test_forecast(client):
    p=client.get('/api/forecast').json(); assert p['arrivals']>0 and len(p['service_minutes'])==3 and p['arrival_interval'][0]<=p['arrivals']<=p['arrival_interval'][1]
    assert client.get('/api/forecast?hour=99').status_code==422
def test_metrics(client):
    m=client.get('/api/metrics').json(); assert m['arrival']['test_rows']==216 and 'Synthetic' in m['provenance']
def test_auth(client):
    assert client.get('/api/queue').status_code==401
    assert client.post('/api/simulate',json={},headers=staff).status_code==401
    assert client.get('/api/audit',headers=staff).status_code==401
def test_workflow(client):
    v=client.post('/api/visits',json={'pharmacy':True}).json(); t=v['token']; h={'X-Visit-Code':v['access_code']}
    assert client.get('/api/visits/'+t).status_code==404
    assert client.get('/api/visits/'+t,headers=h).json()['status']=='waiting'
    path='/api/visits/'+t+'/transition'
    assert client.post(path,json={'action':'complete'},headers=staff).status_code==409
    for i in range(3):
        assert client.post(path,json={'action':'start'},headers=staff).json()['status']=='in_service'
        r=client.post(path,json={'action':'complete'},headers=staff).json(); assert r['status']==('completed' if i==2 else 'waiting')
    assert client.get('/api/visits/'+t,headers=h).json()['status']=='completed'
    assert len(client.get('/api/audit',headers=admin).json())==7
def test_fcfs_and_optional_route(client):
    v=[client.post('/api/visits',json={'pharmacy':False}).json() for i in range(2)]
    path=lambda i:'/api/visits/'+v[i]['token']+'/transition'
    assert client.post(path(1),json={'action':'start'},headers=staff).status_code==409
    for i in range(2):
        for a in ['start','complete']: r=client.post(path(0),json={'action':a},headers=staff); assert r.status_code==200
    assert r.json()['status']=='completed'
def test_simulation_math():
    r=simulate([(0,(2,3,4),True),(0,(2,3,4),True)],(1,1,1),1)
    assert r['mean_wait']==2 and r['patients']==2 and r['completed_by_close']==2
    assert all(0<=x<=100 for x in r['utilization'])
def test_simulation_endpoint(client):
    s=client.post('/api/simulate',headers=admin,json={'rate':25,'registration':3,'doctors':6,'pharmacy':1}).json(); assert sum(s['optimized_staff'])==sum(s['baseline_staff']); assert s['optimized_staff'][1]==6 and s['evaluation_runs']==24
    assert client.post('/api/simulate',headers=admin,json={'rate':0}).status_code==422
def test_reproducibility():
    assert scenario(10,1,(4,12,6),42)==scenario(10,1,(4,12,6),42)
    r=optimize(10,1,(6,2,6),(4,12,6),2); assert sum(r['optimized_staff'])<=16

def test_synthetic_release(client):
    h = client.get('/api/health').json()
    assert h['status'] == 'ok' and h['historical_models_available'] is False
    assert client.get('/api/session').status_code == 200
    assert client.get('/api/forecast?dow=0&hour=10').json()['provenance'] == 'synthetic-trained models'
    s = client.post('/api/simulate', headers=admin, json={'demand_source':'manual','rate':25,'hours':4,'registration':3,'doctors':6,'pharmacy':1,'extra':0,'dow':0,'hour':10})
    assert s.status_code == 200
    body = s.json()
    assert body['baseline_staff'] == [3, 6, 1] and body['optimized_staff'] == [2, 6, 2]
    assert body['baseline']['mean_wait'] == 70.97 and body['optimized']['mean_wait'] == 12.93
    assert client.get('/api/real/forecast?dow=0&hour=10').status_code == 503
    assert client.get('/api/real/profile?dow=0').status_code == 503
    assert client.post('/api/real/next-hour', json={'dow':0,'hour':10,'lag1':24,'lag2':18,'lag3':12}).status_code == 503
    assert client.post('/api/simulate', headers=admin, json={'demand_source':'historical_pattern','dow':0,'historical_hour':10,'rate':1,'hours':1}).status_code == 503
