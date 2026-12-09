"""Audit a locally downloaded OPD event log; requires explicit column mapping.
No public patient data is bundled or uploaded. Does not train deployed models.
"""
import argparse, json
from pathlib import Path
import pandas as pd
p=argparse.ArgumentParser(description=__doc__); p.add_argument('csv'); p.add_argument('--visit',required=True);p.add_argument('--activity',required=True);p.add_argument('--start',required=True);p.add_argument('--end',required=True);p.add_argument('--output',default='artifacts/public_data_audit.json'); a=p.parse_args()
d=pd.read_csv(a.csv); required=[a.visit,a.activity,a.start,a.end]; missing=[c for c in required if c not in d]
if missing: raise SystemExit('Missing columns: '+str(missing)+'; available columns: '+str(list(d.columns)))
s=pd.to_datetime(d[a.start],errors='coerce'); e=pd.to_datetime(d[a.end],errors='coerce'); mins=(e-s).dt.total_seconds()/60; valid=s.notna()&e.notna()&mins.gt(0)&d[a.visit].notna()&d[a.activity].notna()
clean=pd.DataFrame({'activity':d.loc[valid,a.activity],'duration_minutes':mins[valid]}); grouped=clean.groupby('activity').duration_minutes.agg(['count','median','mean']).round(2)
report={'provenance':'User-supplied local CSV; not independently authenticated','rows':len(d),'distinct_visit_ids':int(d[a.visit].nunique()),'valid_positive_duration_rows':int(valid.sum()),'invalid_rows':int((~valid).sum()),'duplicate_rows':int(d.duplicated().sum()),'by_activity':grouped.to_dict(orient='index'),'warning':'Start/end measure activity duration, not waiting time; check event semantics and resource fields before modelling. No patient IDs included in report.'}; out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
