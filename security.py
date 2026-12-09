"""Single-worker research demo security. No patient data or production identity claims."""
import hashlib, hmac, os, secrets, time, threading
from collections import OrderedDict
from urllib.parse import urlsplit
from fastapi import HTTPException, Request

MODE = os.getenv('CAREFLOW_MODE', 'demo')
PUBLIC = os.getenv('CAREFLOW_PUBLIC', '0') == '1'
ORIGIN = os.getenv('CAREFLOW_ORIGIN', '').rstrip('/')
SIGNING = os.getenv('CAREFLOW_SESSION_SECRET', '')
STAFF = os.getenv('CAREFLOW_STAFF_TOKEN', '')
ADMIN = os.getenv('CAREFLOW_ADMIN_TOKEN', '')
TTL = 4 * 3600
COOKIE = 'cf_demo'
if MODE not in ('demo', 'private'):
    raise RuntimeError('CAREFLOW_MODE must be demo or private')
if PUBLIC:
    if MODE != 'demo': raise RuntimeError('Public deployment supports isolated demo mode only')
    u = urlsplit(ORIGIN)
    if u.scheme != 'https' or not u.netloc or u.path or u.query or u.fragment or u.username or len(SIGNING) < 32:
        raise RuntimeError('Public mode requires an HTTPS CAREFLOW_ORIGIN and a random CAREFLOW_SESSION_SECRET of at least 32 characters')
if MODE == 'private' and (min(len(STAFF), len(ADMIN)) < 24 or STAFF == ADMIN):
    raise RuntimeError('Private mode requires distinct random staff/admin keys of at least 24 characters')
SIGNING = (SIGNING or secrets.token_urlsafe(48)).encode()

def equal(a,b):
    return hmac.compare_digest(a.encode(), b.encode())

def issue():
    raw = f'{secrets.token_hex(24)}.{int(time.time()) + TTL}'
    return raw + '.' + hmac.new(SIGNING,raw.encode(),hashlib.sha256).hexdigest()

def scope_of(token):
    try:
        ident, expiry, sig = token.split('.')
        if len(ident)!=48 or len(sig)!=64 or len(expiry)>12 or not all(c in '0123456789abcdef' for c in ident): return None
        if int(expiry)<=time.time(): return None
        raw=f'{ident}.{expiry}'
        if not equal(sig,hmac.new(SIGNING,raw.encode(),hashlib.sha256).hexdigest()): return None
        return 'demo:'+ident
    except (AttributeError, ValueError): return None

def scope(request:Request):
    if MODE=='private': return 'private'
    value=scope_of(request.cookies.get(COOKIE,''))
    if not value: raise HTTPException(401,'Demo session expired or missing. Start a new session.')
    return value

def require(request:Request, role:str):
    if MODE=='demo': return scope(request)
    key=request.headers.get('X-Demo-Key','')
    if equal(key,ADMIN) or (role=='staff' and equal(key,STAFF)): return 'private'
    raise HTTPException(401, f'{role.capitalize()} access required')

# Per-process bounded fixed-window limiter, deliberately not a distributed WAF.
_lock=threading.Lock(); _buckets=OrderedDict()
def allow(key,limit,seconds=60):
    now=time.monotonic()
    with _lock:
        # Expired entries removed; reject novel identities at cap rather than evict live limits.
        for k in list(_buckets):
            if _buckets[k][0]<=now: del _buckets[k]
        if key not in _buckets:
            if len(_buckets)>=8192: return False
            _buckets[key]=(now+seconds,0)
        end,count=_buckets[key]
        if count>=limit:return False
        _buckets[key]=(end,count+1);return True

simulation_slot=threading.BoundedSemaphore(1)
