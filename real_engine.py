from pathlib import Path
from functools import lru_cache
import json,numpy as np,pandas as pd,joblib
from sklearn.base import BaseEstimator,RegressorMixin
ART=Path(__file__).resolve().parent/'artifacts'
def features(t,task):
 t=pd.Series(pd.to_datetime(t)).reset_index(drop=True); d=t.dt.dayofweek; h=t.dt.hour
 x=pd.DataFrame({'dow':d,'hour':h,'sin_hour':np.sin(2*np.pi*h/24),'cos_hour':np.cos(2*np.pi*h/24),'sin_dow':np.sin(2*np.pi*d/7),'cos_dow':np.cos(2*np.pi*d/7)})
 if task=='delay': x['minute']=t.dt.minute
 return x
class GroupMedian(RegressorMixin,BaseEstimator):
 def fit(self,X,y):
  a=X[['dow','hour']].copy(); a['y']=np.asarray(y); self.mapping_=a.groupby(['dow','hour']).y.median().to_dict(); self.median_=float(np.median(y)); return self
 def predict(self,X): return np.array([self.mapping_.get((d,h),self.median_) for d,h in X[['dow','hour']].itertuples(index=False,name=None)])
@lru_cache(maxsize=2)
def load(task): return joblib.load(ART/f'real_{task}.joblib')
def historical_available():
 return all((ART/name).is_file() for name in ('real_arrival.joblib','real_delay.joblib','next_hour.joblib'))
def metrics(): return json.loads((ART/'real_metrics.json').read_text())
def predict(dow,hour,minute=0):
 t=pd.Timestamp('2026-01-05')+pd.Timedelta(days=dow,hours=hour,minutes=minute); result={}
 for task in ('arrival','delay'):
  a=load(task); p=max(0,float(a['model'].predict(features([t],task))[0])); q=a['q']; result[task]={'model':a['name'],'estimate':round(p,2),'interval':[round(max(0,p-q),2),round(p+q,2)]}
 result['provenance']='Historical calendar pattern only; delay is appointment-to-prescription proxy, not clinical wait. Not live hospital data.'; return result

class WeightedEnsemble(RegressorMixin,BaseEstimator):
 def __init__(self,members,weights): self.members=members; self.weights=weights
 def fit(self,X,y):
  for m in self.members: m.fit(X,y)
  return self
 def predict(self,X): return np.average([np.maximum(0,m.predict(X)) for m in self.members],axis=0,weights=self.weights)

def daily_profile(dow):
 t=pd.date_range(pd.Timestamp('2026-01-05')+pd.Timedelta(days=dow),periods=24,freq='h'); a=load('arrival'); p=np.maximum(0,a['model'].predict(features(t,'arrival'))); q=a['q']; return {'model':a['name'],'points':[{'hour':i,'estimate':round(float(x),2),'lower':round(max(0,float(x)-q),2),'upper':round(float(x)+q,2)} for i,x in enumerate(p)],'provenance':'Calendar-only historical pattern, not live demand.'}

class Persistence(RegressorMixin,BaseEstimator):
 def fit(self,X,y): return self
 def predict(self,X): return X['lag1'].to_numpy()

class CalendarOnly(RegressorMixin,BaseEstimator):
 def __init__(self,model): self.model=model
 def fit(self,X,y): self.model.fit(X.drop(columns=['lag1','lag2','lag3','mean3','trend']),y); return self
 def predict(self,X): return self.model.predict(X.drop(columns=['lag1','lag2','lag3','mean3','trend']))

def lag_features(t,prev):
 x=features(t,'arrival'); a=np.asarray(prev,dtype=float); x['lag1']=a[:,0];x['lag2']=a[:,1];x['lag3']=a[:,2];x['mean3']=a.mean(axis=1);x['trend']=a[:,0]-a[:,2];return x

@lru_cache(maxsize=1)
def load_next(): return joblib.load(ART/'next_hour.joblib')
def next_metrics(): return json.loads((ART/'next_metrics.json').read_text())
def predict_next(dow,hour,previous):
 t=pd.Timestamp('2026-01-05')+pd.Timedelta(days=dow,hours=hour); a=load_next(); p=max(0,float(a['model'].predict(lag_features([t],[previous]))[0])); q=a['q'];return {'estimate':round(p,2),'interval':[round(max(0,p-q),2),round(p+q,2)],'model':a['name'],'provenance':'Next-hour recorded-appointment forecast conditional on user-provided completed hourly counts; not a live feed.'}
