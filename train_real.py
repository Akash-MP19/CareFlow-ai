"""Chronological model selection on supplied HospitalOPD data."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='2'
from pathlib import Path
import sys,json,hashlib,platform
import numpy as np,pandas as pd,joblib,sklearn
from sklearn.ensemble import RandomForestRegressor,ExtraTreesRegressor,HistGradientBoostingRegressor,GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error,mean_squared_error
from sklearn.dummy import DummyRegressor
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
from catboost import CatBoostRegressor
from real_engine import features,GroupMedian
OUT=Path(__file__).resolve().parent/'artifacts'; OUT.mkdir(exist_ok=True)
DATES=['2025-09-01','2025-12-01','2026-01-01','2026-02-01','2026-04-07']
def candidates():
 return {'global median':DummyRegressor(strategy='median'),'weekday/hour median':GroupMedian(),'Random Forest':RandomForestRegressor(n_estimators=60,min_samples_leaf=20,max_features=.85,n_jobs=2,random_state=42),'Extra Trees':ExtraTreesRegressor(n_estimators=60,min_samples_leaf=20,max_features=.85,n_jobs=2,random_state=42),'Histogram Gradient Boosting':HistGradientBoostingRegressor(loss='absolute_error',max_iter=80,max_leaf_nodes=15,l2_regularization=2,random_state=42),'Gradient Boosting':GradientBoostingRegressor(loss='absolute_error',n_estimators=60,max_depth=3,min_samples_leaf=20,random_state=42),'XGBoost':XGBRegressor(objective='reg:absoluteerror',n_estimators=80,max_depth=4,learning_rate=.05,n_jobs=2,random_state=42),'LightGBM':LGBMRegressor(objective='regression_l1',n_estimators=80,num_leaves=15,min_child_samples=25,learning_rate=.05,n_jobs=2,verbosity=-1,random_state=42),'CatBoost':CatBoostRegressor(loss_function='MAE',iterations=120,depth=5,learning_rate=.08,thread_count=2,random_seed=42,verbose=False,allow_writing_files=False)}
def run(d,task):
 tr,va,ca,te=[d[(d.t>=a)&(d.t<b)].copy() for a,b in zip(DATES,DATES[1:])]; xs=[features(s.t,task) for s in [tr,va,ca,te]]; ys=[s.y.to_numpy() for s in [tr,va,ca,te]]
 scores=[]; fitted={}
 for name,m in candidates().items():
  m.fit(xs[0],ys[0]); score=mean_absolute_error(ys[1],np.maximum(0,m.predict(xs[1]))); scores.append({'model':name,'validation_mae':float(score)}); fitted[name]=m; print(task,name,round(score,3),flush=True)
 scores.sort(key=lambda r:r['validation_mae']); win=scores[0]['model']; xx=pd.concat(xs[:2],ignore_index=True); yy=np.concatenate(ys[:2]);
 for row in scores:
  m=fitted[row['model']]; m.fit(xx,yy); p=np.maximum(0,m.predict(xs[3])); row.update(test_mae=float(mean_absolute_error(ys[3],p)),test_rmse=float(mean_squared_error(ys[3],p)**.5))
 m=fitted[win]; res=np.abs(ys[2]-np.maximum(0,m.predict(xs[2]))); q=float(np.sort(res)[min(len(res)-1,int(np.ceil((len(res)+1)*.8))-1)]); p=np.maximum(0,m.predict(xs[3])); base=next(r for r in scores if r['model']=='weekday/hour median'); actual=scores[0]
 joblib.dump({'model':m,'q':q,'name':win,'task':task},OUT/f'real_{task}.joblib',compress=3)
 out={'winner':win,'train_rows':len(tr),'validation_rows':len(va),'refit_rows':len(tr)+len(va),'calibration_rows':len(ca),'test_rows':len(te),'baseline_mae':base['test_mae'],'model_mae':actual['test_mae'],'rmse':actual['test_rmse'],'interval_coverage':float(np.mean(np.abs(ys[3]-p)<=q)),'interval_halfwidth':q,'comparison':scores,'target_mean_test':float(np.mean(ys[3])),'target_median_test':float(np.median(ys[3]))}; print('WINNER',task,win,out['model_mae'],flush=True); return out
def main(path):
 raw=pd.read_csv(path); a='appointment_start_datetime'; b='prescription_start_datetime'; e='prescription_end_datetime'; raw[[a,b,e]]=raw[[a,b,e]].apply(lambda s:pd.to_datetime(s,format='mixed',errors='coerce')); v=raw.groupby('appointment_id',as_index=False).agg(t=(a,'min'),first=(b,'min')); v['delay']=(v['first']-v.t).dt.total_seconds()/60
 orders=raw.drop_duplicates('prescription_order_id'); duration=(orders[e]-orders[b]).dt.total_seconds()/60
 w=v[(v.t>=DATES[0])&(v.t<DATES[-1])].copy(); observed=pd.DatetimeIndex(w.t.dt.normalize().unique()).sort_values(); hours=pd.DatetimeIndex([d+pd.Timedelta(hours=h) for d in observed for h in range(24)]); cnt=w.groupby(w.t.dt.floor('h')).size(); arr=pd.DataFrame({'t':hours,'y':cnt.reindex(hours,fill_value=0).to_numpy()}); delay=w[w.delay.between(0,1440)][['t','delay']].rename(columns={'delay':'y'}).sort_values('t')
 audit={'source':'HospitalOPD-noname.csv (user supplied)','sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'raw_rows':len(raw),'unique_appointments':len(v),'unique_patients':int(raw.patient_id.nunique()),'unique_prescription_orders':len(orders),'appointment_min':str(v.t.min()),'appointment_max':str(v.t.max()),'missing_first_prescription':int(v.delay.isna().sum()),'negative_delay':int((v.delay<0).sum()),'delay_over_24h':int((v.delay>1440).sum()),'zero_order_duration':int((duration==0).sum()),'negative_order_duration':int((duration<0).sum()),'missing_order_duration':int(duration.isna().sum()),'valid_order_duration_count':int(duration.notna().sum()),'observed_days':len(observed),'missing_days_in_window':int((pd.Timestamp(DATES[-1])-pd.Timestamp(DATES[0])).days-len(observed)),'window_appointments':len(w),'delay_eligible':len(delay),'delay_excluded':len(w)-len(delay),'note':'Sep 2025 onward due to abrupt earlier volume change; exclude partial last day. Hours with no records on observed dates counted as zero; wholly missing dates excluded. Appointment start is recorded event, not confirmed physical arrival. Delay is first prescription start minus appointment start, not validated queue wait. Cohort restricts delay to 0–1440 minutes; out-of-range and missing excluded. No actual staffing or consultation duration labels.'}
 (OUT/'real_audit.json').write_text(json.dumps(audit,indent=2)); print(audit,flush=True)
 metrics={'provenance':'Real historical HospitalOPD uploaded CSV; restricted evaluation cohort. Simulator remains synthetic.','split':'Train Sep–Nov 2025; select Dec 2025; refit Sep–Dec; calibrate Jan 2026; test Feb 1–Apr 6 2026.','baseline':'Weekday/hour median; validation MAE selects winner before test. All candidates refit on same train+validation.','audit':audit,'arrival':run(arr,'arrival'),'delay':run(delay,'delay'),'versions':{'python':platform.python_version(),'sklearn':sklearn.__version__,'numpy':np.__version__,'pandas':pd.__version__}}
 (OUT/'real_metrics.json').write_text(json.dumps(metrics,indent=2))
if __name__=='__main__': main(sys.argv[1])
