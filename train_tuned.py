"""Bounded Optuna search and blending, using two chronological validation folds."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='2'
import sys,json,hashlib,itertools,warnings
from pathlib import Path
import numpy as np,pandas as pd,joblib,optuna
from sklearn.metrics import mean_absolute_error,mean_squared_error
from sklearn.base import clone
from train_real import candidates
from real_engine import features,WeightedEnsemble
warnings.filterwarnings('ignore',message='X does not have valid feature names')
optuna.logging.set_verbosity(optuna.logging.WARNING)
OUT=Path(__file__).resolve().parent/'artifacts'; TRIALS=int(os.environ.get('CF_TRIALS','6'))
def params(f,t):
 lr=t.suggest_float('learning_rate',.025,.15,log=True)
 if f=='LightGBM': return dict(n_estimators=t.suggest_int('n_estimators',40,160,step=40),learning_rate=lr,num_leaves=t.suggest_int('num_leaves',7,31,step=8),min_child_samples=t.suggest_int('min_child_samples',15,75,step=15),reg_lambda=t.suggest_float('reg_lambda',.1,10,log=True))
 if f=='CatBoost': return dict(iterations=t.suggest_int('iterations',40,120,step=40),depth=t.suggest_int('depth',3,6),learning_rate=lr,l2_leaf_reg=t.suggest_float('l2_leaf_reg',1,12,log=True))
 if f=='XGBoost': return dict(n_estimators=t.suggest_int('n_estimators',40,120,step=40),max_depth=t.suggest_int('max_depth',2,5),learning_rate=lr,min_child_weight=t.suggest_int('min_child_weight',5,35,step=10),reg_lambda=t.suggest_float('reg_lambda',.1,10,log=True))
 return dict(max_iter=t.suggest_int('max_iter',40,120,step=40),max_leaf_nodes=t.suggest_int('max_leaf_nodes',7,31,step=8),learning_rate=lr,min_samples_leaf=t.suggest_int('min_samples_leaf',15,75,step=15),l2_regularization=t.suggest_float('l2_regularization',.1,10,log=True))
def run(d,task):
 d=d.sort_values('t').reset_index(drop=True); X=features(d.t,task); y=d.y.to_numpy(); t=d.t
 folds=[(np.flatnonzero(t<b),np.flatnonzero((t>=b)&(t<e))) for b,e in [('2025-11-01','2025-12-01'),('2025-12-01','2026-01-01')]]
 train=np.flatnonzero(t<'2026-01-01'); cal=np.flatnonzero((t>='2026-01-01')&(t<'2026-02-01')); test=np.flatnonzero(t>='2026-02-01')
 valy=np.concatenate([y[v] for _,v in folds]); n1=len(folds[0][1]);
 def pred(m): return np.concatenate([np.maximum(0,clone(m).fit(X.iloc[a],y[a]).predict(X.iloc[b])) for a,b in folds])
 def fold_scores(p): return [float(mean_absolute_error(valy[:n1],p[:n1])),float(mean_absolute_error(valy[n1:],p[n1:]))]
 def score(p): return float(np.mean(fold_scores(p)))
 models=candidates(); predictions={}; tuning={}; rows=[]
 for name,m in models.items():
  p=pred(m); predictions[name]=p; print(task,name,round(score(p),3),flush=True)
 families=['LightGBM','CatBoost','XGBoost','Histogram Gradient Boosting']
 for f in families:
  study=optuna.create_study(direction='minimize',sampler=optuna.samplers.TPESampler(seed=42,n_startup_trials=4))
  def objective(trial): return score(pred(clone(models[f]).set_params(**params(f,trial))))
  study.optimize(objective,n_trials=TRIALS)
  name='Tuned '+f; m=clone(models[f]).set_params(**study.best_params); models[name]=m; predictions[name]=pred(m); tuning[name]={'params':study.best_params,'trials':len(study.trials),'best_cv_mae':study.best_value,'trial_scores':[float(z.value) for z in study.trials]}; print(task,name,round(study.best_value,3),flush=True)
 names=[min([f,'Tuned '+f],key=lambda z:score(predictions[z])) for f in families]; names.sort(key=lambda z:score(predictions[z])); names=names[:3]
 base='weekday/hour median'; combos=[(names,[1/3]*3),(names+[base],[.25]*4)]
 for w in itertools.product(range(5),repeat=4):
  if sum(w)==4 and sum(x>0 for x in w)>=2: combos.append((names+[base],[x/4 for x in w]))
 nn,ww=min(combos,key=lambda z:score(np.average([predictions[n] for n in z[0]],axis=0,weights=z[1])))
 nn,ww=zip(*[(n,w) for n,w in zip(nn,ww) if w>0]); nn=list(nn); ww=list(ww)
 for name,ns,ws in [('Equal-weight ensemble',names,[1/3]*3),('Validation-weighted ensemble',nn,ww)]:
  models[name]=WeightedEnsemble([clone(models[n]) for n in ns],ws); predictions[name]=np.average([predictions[n] for n in ns],axis=0,weights=ws); tuning[name]={'members':dict(zip(ns,ws)),'search':'Validation-only blend; weights in 0.25 increments plus equal blends'}; print(task,name,round(score(predictions[name]),3),flush=True)
 for name,p in predictions.items(): rows.append({'model':name,'validation_mae':score(p),'fold_mae':fold_scores(p)})
 rows.sort(key=lambda r:r['validation_mae']); win=rows[0]['model']
 for row in rows:
  name=row['model']; m=models[name]; m.fit(X.iloc[train],y[train]); p=np.maximum(0,m.predict(X.iloc[test])); row.update(test_mae=float(mean_absolute_error(y[test],p)),test_rmse=float(mean_squared_error(y[test],p)**.5))
 m=models[win]; p=np.maximum(0,m.predict(X.iloc[test])); res=np.abs(y[cal]-np.maximum(0,m.predict(X.iloc[cal]))); q=float(np.sort(res)[min(len(res)-1,int(np.ceil((len(res)+1)*.8))-1)])
 joblib.dump({'model':m,'q':q,'name':win,'task':task},OUT/f'real_{task}.joblib',compress=3)
 rng=np.random.default_rng(42); imp=[]; groups={'weekday':['dow','sin_dow','cos_dow'],'hour':['hour','sin_hour','cos_hour']};
 if task=='delay':groups['minute']=['minute']
 for name,cols in groups.items():
  scores=[]
  for _ in range(5):
   xp=X.iloc[test].copy(); xp[cols]=xp[cols].to_numpy()[rng.permutation(len(xp))]; scores.append(float(mean_absolute_error(y[test],np.maximum(0,m.predict(xp)))))
  imp.append({'feature_group':name,'mae_increase':float(np.mean(scores)-rows[0]['test_mae'])})
 out={'winner':win,'train_rows':len(folds[0][0]),'validation_rows':len(valy),'refit_rows':len(train),'calibration_rows':len(cal),'test_rows':len(test),'baseline_mae':next(r['test_mae'] for r in rows if r['model']==base),'model_mae':rows[0]['test_mae'],'rmse':rows[0]['test_rmse'],'interval_coverage':float(np.mean(np.abs(y[test]-p)<=q)),'interval_halfwidth':q,'comparison':rows,'tuning':tuning,'importance':imp,'target_mean_test':float(np.mean(y[test])),'target_median_test':float(np.median(y[test]))}; print('WINNER',task,win,out['model_mae'],flush=True); return out

def main(path):
 raw=pd.read_csv(path,usecols=['appointment_id','appointment_start_datetime','prescription_start_datetime']); a='appointment_start_datetime'; b='prescription_start_datetime'; raw[[a,b]]=raw[[a,b]].apply(lambda s:pd.to_datetime(s,format='mixed',errors='coerce')); v=raw.groupby('appointment_id',as_index=False).agg(t=(a,'min'),first=(b,'min')); v['delay']=(v['first']-v.t).dt.total_seconds()/60; w=v[(v.t>='2025-09-01')&(v.t<'2026-04-07')]; observed=pd.DatetimeIndex(w.t.dt.normalize().unique()).sort_values(); hours=pd.DatetimeIndex([d+pd.Timedelta(hours=h) for d in observed for h in range(24)]); cnt=w.groupby(w.t.dt.floor('h')).size(); arr=pd.DataFrame({'t':hours,'y':cnt.reindex(hours,fill_value=0).to_numpy()}); delay=w[w.delay.between(0,1440)][['t','delay']].rename(columns={'delay':'y'}).sort_values('t')
 old=json.loads((OUT/'v02_metrics.json').read_text()); assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==old['audit']['sha256'],'Different source CSV; audit before using.'
 m={'provenance':'Real historical HospitalOPD; same previously reported retrospective test period. No new independent test. Simulator uses synthetic service assumptions.','split':'Fold 1: Sep–Oct train / Nov validate; fold 2: Sep–Nov train / Dec validate. Refit Sep–Dec; calibrate Jan; retrospective test Feb 1–Apr 6 2026.','baseline':'Mean of two monthly validation MAEs selects model and blend weights. Test not used by training script; already seen in v0.2, so not fresh external validation.','audit':old['audit'],'trials_per_family':TRIALS,'arrival':run(arr,'arrival'),'delay':run(delay,'delay'),'versions':old['versions'],'prior_version':{k:{'winner':old[k]['winner'],'model_mae':old[k]['model_mae']} for k in ('arrival','delay')}}
 (OUT/'real_metrics.json').write_text(json.dumps(m,indent=2))
if __name__=='__main__': main(sys.argv[1])
