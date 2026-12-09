"""Next-hour forecast, using only counts from the three preceding completed hours."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='2'
import sys,json,hashlib,itertools,warnings
from pathlib import Path
import numpy as np,pandas as pd,joblib,optuna
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error,mean_squared_error
from train_real import candidates
from train_tuned import params
from real_engine import lag_features,Persistence,CalendarOnly,WeightedEnsemble
warnings.filterwarnings('ignore',message='X does not have valid feature names');optuna.logging.set_verbosity(optuna.logging.WARNING)
OUT=Path(__file__).resolve().parent/'artifacts'
def main(path):
 audit=json.loads((OUT/'real_audit.json').read_text()); assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==audit['sha256']
 raw=pd.read_csv(path,usecols=['appointment_id','appointment_start_datetime']); raw['appointment_start_datetime']=pd.to_datetime(raw.appointment_start_datetime,format='mixed',errors='coerce'); t=raw.groupby('appointment_id').appointment_start_datetime.min();t=t[(t>='2025-09-01')&(t<'2026-04-07')]; days=pd.DatetimeIndex(t.dt.normalize().unique()).sort_values(); idx=pd.date_range('2025-09-01','2026-04-06 23:00',freq='h'); obs=idx.normalize().isin(days); y=t.groupby(t.dt.floor('h')).size().reindex(idx,fill_value=0).astype(float);y.loc[~obs]=np.nan
 d=pd.DataFrame({'t':idx,'y':y.to_numpy()});
 for i in range(1,4):d['lag'+str(i)]=d.y.shift(i)
 d=d.dropna().reset_index(drop=True); X=lag_features(d.t,d[['lag1','lag2','lag3']]);y=d.y.to_numpy();t=d.t
 folds=[(np.flatnonzero(t<b),np.flatnonzero((t>=b)&(t<e))) for b,e in [('2025-11-01','2025-12-01'),('2025-12-01','2026-01-01')]];train=np.flatnonzero(t<'2026-01-01');cal=np.flatnonzero((t>='2026-01-01')&(t<'2026-02-01'));test=np.flatnonzero(t>='2026-02-01');vy=np.concatenate([y[b] for _,b in folds]); n=len(folds[0][1]);
 def pred(m):return np.concatenate([np.maximum(0,clone(m).fit(X.iloc[a],y[a]).predict(X.iloc[b])) for a,b in folds])
 def score(p):return float(np.mean([mean_absolute_error(vy[:n],p[:n]),mean_absolute_error(vy[n:],p[n:])]))
 c=candidates(); prior=c['LightGBM'];models={'Persistence (previous hour)':Persistence(),'Calendar median':CalendarOnly(c['weekday/hour median']),'Calendar LightGBM (fixed)':CalendarOnly(prior),'LightGBM + lags':c['LightGBM'],'Histogram Gradient Boosting + lags':c['Histogram Gradient Boosting'],'CatBoost + lags':c['CatBoost']}; ps={k:pred(m) for k,m in models.items()};tuning={}
 for f in ['LightGBM','Histogram Gradient Boosting','CatBoost']:
  study=optuna.create_study(direction='minimize',sampler=optuna.samplers.TPESampler(seed=43,n_startup_trials=4)); study.optimize(lambda trial:score(pred(clone(c[f]).set_params(**params(f,trial)))),n_trials=6);name='Tuned '+f+' + lags'; models[name]=clone(c[f]).set_params(**study.best_params);ps[name]=pred(models[name]);tuning[name]=study.best_params
 names=sorted([n for n in models if '+ lags' in n],key=lambda n:score(ps[n]))[:3];weights=min([w for w in itertools.product(range(5),repeat=3) if sum(w)==4 and sum(i>0 for i in w)>=2],key=lambda w:score(np.average([ps[n] for n in names],axis=0,weights=w)));members=[(n,w/4) for n,w in zip(names,weights) if w]; name='Weighted lag ensemble';models[name]=WeightedEnsemble([clone(models[n]) for n,w in members],[w for n,w in members]);ps[name]=np.average([ps[n] for n,w in members],axis=0,weights=[w for n,w in members]);tuning[name]={'members':dict(members)}
 rows=sorted([{'model':k,'validation_mae':score(p)} for k,p in ps.items()],key=lambda r:r['validation_mae']);win=rows[0]['model']
 for r in rows:
  m=models[r['model']];m.fit(X.iloc[train],y[train]);p=np.maximum(0,m.predict(X.iloc[test]));r.update(test_mae=float(mean_absolute_error(y[test],p)),test_rmse=float(mean_squared_error(y[test],p)**.5))
 m=models[win];r=np.abs(y[cal]-np.maximum(0,m.predict(X.iloc[cal])));q=float(np.sort(r)[min(len(r)-1,int(np.ceil((len(r)+1)*.8))-1)]);p=np.maximum(0,m.predict(X.iloc[test]));joblib.dump({'model':m,'name':win,'q':q},OUT/'next_hour.joblib',compress=3)
 out={'winner':win,'comparison':rows,'tuning':tuning,'test_rows':len(test),'calibration_rows':len(cal),'refit_rows':len(train),'interval_coverage':float(np.mean(np.abs(y[test]-p)<=q)),'interval_halfwidth':q,'test_mae':rows[0]['test_mae'],'calendar_mae':next(r['test_mae'] for r in rows if r['model']=='Calendar LightGBM (fixed)'),'provenance':'Same retrospective HospitalOPD period; only preceding three complete recorded hours are used. Missing dates excluded, zeros within observed dates assume complete logs. No fresh independent test or live feed.'};(OUT/'next_metrics.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main(sys.argv[1])
