from pathlib import Path
from contextlib import asynccontextmanager
import os, sqlite3, datetime, secrets, hashlib
import security as sec
from fastapi import FastAPI, HTTPException, Header, Depends, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from engine import models,forecast,optimize,STAGES
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('CAREFLOW_DB',str(ROOT/'data'/'careflow.sqlite3')))
def db():
    c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row; return c

def init():
    DB.parent.mkdir(parents=True,exist_ok=True)
    with db() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS visits(id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT UNIQUE NOT NULL, secret TEXT NOT NULL, stage INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'waiting', created TEXT NOT NULL, updated TEXT NOT NULL, pharmacy INTEGER NOT NULL, scope TEXT NOT NULL DEFAULT 'private'); CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, visit_id INTEGER NOT NULL, action TEXT NOT NULL, stage INTEGER NOT NULL, at TEXT NOT NULL);""")
        if 'scope' not in {r[1] for r in c.execute('PRAGMA table_info(visits)')}:
            c.execute("ALTER TABLE visits ADD COLUMN scope TEXT NOT NULL DEFAULT 'private'")
        c.execute('CREATE INDEX IF NOT EXISTS visits_scope_queue ON visits(scope,stage,status,updated,id)')
        purge(c)

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def purge(c):
    cutoff=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(seconds=sec.TTL)).isoformat()
    c.execute("DELETE FROM events WHERE visit_id IN (SELECT id FROM visits WHERE scope LIKE 'demo:%' AND created<?)",(cutoff,))
    c.execute("DELETE FROM visits WHERE scope LIKE 'demo:%' AND created<?",(cutoff,))
def staff(request:Request): return sec.require(request,'staff')
def admin(request:Request): return sec.require(request,'administrator')
@asynccontextmanager
async def lifespan(app):
    init(); models()
    for fn,arg in ((load,'arrival'),(load,'delay'),(load_next,None)):
        try: fn(arg) if arg is not None else fn()
        except FileNotFoundError: pass
    yield
app=FastAPI(title='CareFlow AI — Adaptive Hospital Operations Intelligence', version='0.4.1', description='Evidence-led. Human-supervised. Research prototype for historical appointment forecasting, anonymous queue workflows and synthetic resource simulation. No live hospital feed or clinical decision support. Do not enter personal or medical information.', lifespan=lifespan, docs_url=None if sec.PUBLIC else "/docs", redoc_url=None if sec.PUBLIC else "/redoc", openapi_url=None if sec.PUBLIC else "/openapi.json")
@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse({'detail':'Invalid request. Check allowed fields and numeric limits.'},status_code=422)

@app.middleware('http')
async def guard(request:Request,call_next):
    path=request.url.path
    def reject(code,message): return JSONResponse({'detail':message},status_code=code,headers={'Retry-After':'60'} if code==429 else {})
    response=None
    if path.startswith('/api/'):
        peer=request.client.host if request.client else 'unknown'
        origin=request.headers.get('origin')
        expected=sec.ORIGIN or str(request.base_url).rstrip('/')
        if request.method not in ('GET','HEAD','OPTIONS') and (origin is not None and origin!=expected or request.headers.get('sec-fetch-site')=='cross-site'):
            response=reject(403,'Cross-origin requests are not allowed')
        elif request.method in ('POST','PUT','PATCH','DELETE'):
            length=request.headers.get('content-length','')
            if request.headers.get('transfer-encoding') or not length.isdecimal() or len(length)>8 or int(length)>8192:
                response=reject(413,'Request body exceeds supported size')
        if response is None and path!='/api/health':
            if not sec.allow(('global',),1200) or not sec.allow(('peer',peer),240): response=reject(429,'Request limit reached; retry shortly')
            elif path=='/api/session' and not sec.allow(('session',peer),30): response=reject(429,'Session request limit reached')
            elif path=='/api/simulate' and not sec.allow(('simulation',sec.scope_of(request.cookies.get(sec.COOKIE,'')) or peer),6): response=reject(429,'Simulation limit reached')
    if response is None: response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
    if path not in ('/docs','/redoc','/docs/oauth2-redirect'):
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    if path.startswith('/api/') or path=='/': response.headers['Cache-Control']='no-store'
    if sec.PUBLIC: response.headers['Strict-Transport-Security']='max-age=31536000'
    return response

@app.get('/api/session')
def session(request:Request,response:Response):
    if sec.MODE=='demo' and not sec.scope_of(request.cookies.get(sec.COOKIE,'')):
        response.set_cookie(sec.COOKIE,sec.issue(),max_age=sec.TTL,httponly=True,secure=sec.PUBLIC,samesite='strict',path='/')
    return {'mode':sec.MODE,'isolated':sec.MODE=='demo','public':sec.PUBLIC,'session_hours':sec.TTL//3600,'docs_enabled':not sec.PUBLIC}

app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.get('/')
def index(): return FileResponse(ROOT/'static'/'index.html')
@app.get('/api/health')
def health():
    with db() as c: c.execute('SELECT 1').fetchone()
    return {'status':'ok','mode':'research prototype; historical models and synthetic simulation','access_mode':sec.MODE,'historical_models_available':historical_available()}
@app.get('/api/forecast')
def prediction(dow:int=0,hour:int=10):
    if not 0<=dow<=6 or not 8<=hour<=15: raise HTTPException(422,'Day 0–6; hour 8–15')
    return forecast(dow,hour)
@app.get('/api/metrics')
def metrics(): return models()[4]
class Scenario(BaseModel):
    model_config=ConfigDict(extra="forbid")
    rate:float=Field(25,ge=1,le=100); hours:int=Field(4,ge=1,le=8); registration:int=Field(2,ge=1,le=6); doctors:int=Field(4,ge=1,le=10); pharmacy:int=Field(2,ge=1,le=6); extra:int=Field(0,ge=0,le=2); dow:int=Field(0,ge=0,le=6); hour:int=Field(10,ge=8,le=15); demand_source:Literal['manual','historical_pattern','recent_counts']='manual'; historical_hour:int=Field(10,ge=0,le=23); lag1:int|None=Field(None,ge=0,le=1000); lag2:int|None=Field(None,ge=0,le=1000); lag3:int|None=Field(None,ge=0,le=1000)
def _require_historical(fn,*args):
    try: return fn(*args)
    except FileNotFoundError: raise HTTPException(503,'Historical model artifact is unavailable in this checkout; synthetic workflows remain available.')
@app.post('/api/simulate',dependencies=[Depends(admin)])
def simulation(s:Scenario):
    rate=s.rate
    if s.demand_source=='historical_pattern':
        rate=float(_require_historical(real_predict,s.dow,s.historical_hour)['arrival']['estimate'])
    elif s.demand_source=='recent_counts':
        if any(v is None for v in (s.lag1,s.lag2,s.lag3)): raise HTTPException(422,'Three completed hourly counts required')
        rate=float(_require_historical(predict_next,s.dow,s.historical_hour,[s.lag1,s.lag2,s.lag3])['estimate'])
    if not 1<=rate<=100: raise HTTPException(422,'Demand estimate outside simulator range 1–100; choose another hour or manual scenario.')
    if not sec.simulation_slot.acquire(blocking=False): raise HTTPException(429,'Simulation already running; retry shortly',headers={'Retry-After':'5'})
    try: result=optimize(rate,s.hours,(s.registration,s.doctors,s.pharmacy),forecast(s.dow,s.hour)['service_minutes'],s.extra)
    finally: sec.simulation_slot.release()
    result.update(demand_source=s.demand_source,scenario_rate=rate,demand_note='Model-estimated recorded appointment count used as a constant hypothetical arrival rate; service durations and staffing assumptions are synthetic.' if s.demand_source!='manual' else 'Manual hypothetical arrival rate; synthetic service assumptions.')
    return result
class Visit(BaseModel):
    model_config=ConfigDict(extra="forbid")
    pharmacy:bool=True
@app.post('/api/visits')
def register(v:Visit, scope:str=Depends(sec.scope)):
    tok='CF-'+secrets.token_hex(8).upper(); secret=secrets.token_urlsafe(18); t=now()
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); purge(c)
        if scope.startswith('demo:') and (c.execute('SELECT COUNT(*) FROM visits WHERE scope=?',(scope,)).fetchone()[0]>=50 or c.execute("SELECT COUNT(*) FROM visits WHERE scope LIKE 'demo:%'").fetchone()[0]>=5000): raise HTTPException(429,'Demo visit capacity reached')
        cur=c.execute('INSERT INTO visits(token,secret,created,updated,pharmacy,scope) VALUES(?,?,?,?,?,?)',(tok,'sha256:'+hashlib.sha256(secret.encode()).hexdigest(),t,t,int(v.pharmacy),scope)); c.execute('INSERT INTO events(visit_id,action,stage,at) VALUES(?,?,?,?)',(cur.lastrowid,'registered',0,t))
    return {'token':tok,'access_code':secret,'stage':STAGES[0],'status':'waiting'}
@app.get('/api/visits/{token}')
def status(token:str,x_visit_code:str=Header(''),scope:str=Depends(sec.scope)):
    with db() as c:
        v=c.execute('SELECT * FROM visits WHERE token=? AND scope=?',(token,scope)).fetchone()
        hashed='sha256:'+hashlib.sha256(x_visit_code.encode()).hexdigest()
        if not v or not x_visit_code or not sec.equal(v['secret'],hashed if v['secret'].startswith('sha256:') else x_visit_code): raise HTTPException(404,'Token or access code invalid')
        ahead=c.execute("SELECT COUNT(*) FROM visits WHERE scope=? AND stage=? AND status='waiting' AND (updated<? OR (updated=? AND id<?))",(scope,v['stage'],v['updated'],v['updated'],v['id'])).fetchone()[0] if v['status']=='waiting' else 0
    return {'token':v['token'],'stage':STAGES[v['stage']],'status':v['status'],'ahead':ahead,'updated':v['updated']}
@app.get('/api/queue')
def queue(scope:str=Depends(staff)):
    with db() as c:
        rows=c.execute("SELECT token,stage,status,created,updated FROM visits WHERE scope=? ORDER BY CASE WHEN status='completed' THEN 1 ELSE 0 END,updated,id LIMIT 200",(scope,)).fetchall()
        return [{'token':v['token'],'stage':STAGES[v['stage']],'status':v['status'],'created':v['created'],'updated':v['updated']} for v in rows]
class Transition(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['start','complete']
@app.post('/api/visits/{token}/transition')
def transition(token:str,body:Transition,scope:str=Depends(staff)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); v=c.execute('SELECT * FROM visits WHERE token=? AND scope=?',(token,scope)).fetchone()
        if not v: raise HTTPException(404,'Unknown token')
        stage=v['stage']; t=now()
        if body.action=='start' and v['status']=='waiting':
            first=c.execute("SELECT token FROM visits WHERE scope=? AND stage=? AND status='waiting' ORDER BY updated,id LIMIT 1",(scope,stage)).fetchone()
            if first['token']!=token: raise HTTPException(409,'Start the earliest waiting token at this station first')
            st='in_service'
        elif body.action=='complete' and v['status']=='in_service':
            if stage==2 or (stage==1 and not v['pharmacy']): st='completed'
            else: stage+=1; st='waiting'
        else: raise HTTPException(409,'Invalid workflow transition')
        c.execute('UPDATE visits SET stage=?,status=?,updated=? WHERE id=?',(stage,st,t,v['id'])); c.execute('INSERT INTO events(visit_id,action,stage,at) VALUES(?,?,?,?)',(v['id'],body.action,v['stage'],t))
    return {'token':token,'stage':STAGES[stage],'status':st}
@app.get('/api/audit')
def audit(scope:str=Depends(admin)):
    with db() as c: return [dict(r) for r in c.execute('SELECT v.token,e.action,e.stage,e.at FROM events e JOIN visits v ON v.id=e.visit_id WHERE v.scope=? ORDER BY e.id DESC LIMIT 100',(scope,))]

# Real historical research models, deliberately isolated from synthetic operational simulation.
from real_engine import predict as real_predict, metrics as real_metrics, historical_available
@app.get('/api/real/forecast')
def historical_forecast(dow:int=0,hour:int=10,minute:int=0):
    if not 0<=dow<=6 or not 0<=hour<=23 or not 0<=minute<=59:
        raise HTTPException(422,'Weekday 0–6, hour 0–23, minute 0–59')
    return _require_historical(real_predict,dow,hour,minute)
@app.get('/api/real/metrics')
def historical_metrics(): return real_metrics()

from real_engine import daily_profile
@app.get('/api/real/profile')
def historical_profile(dow:int=0):
    if not 0<=dow<=6: raise HTTPException(422,'Weekday 0–6')
    return _require_historical(daily_profile,dow)

from real_engine import predict_next, next_metrics, load, load_next
class NextHour(BaseModel):
    model_config=ConfigDict(extra="forbid")
    dow:int=Field(0,ge=0,le=6)
    hour:int=Field(10,ge=0,le=23)
    lag1:int=Field(ge=0,le=1000)
    lag2:int=Field(ge=0,le=1000)
    lag3:int=Field(ge=0,le=1000)
@app.post('/api/real/next-hour')
def next_hour(s:NextHour): return _require_historical(predict_next,s.dow,s.hour,[s.lag1,s.lag2,s.lag3])
@app.get('/api/real/next-metrics')
def next_benchmark(): return next_metrics()
