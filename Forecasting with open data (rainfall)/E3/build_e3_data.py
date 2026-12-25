"""Build E3 task-compatible tree data with stale IPC and post-report rainfall."""
from pathlib import Path
from bisect import bisect_right
from collections import defaultdict
import json, math
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data'/'Model dataset'/'tree'
OUT=Path(__file__).resolve().parent/'data';OUT.mkdir(exist_ok=True)
IPC=ROOT/'data'/'processed'/'zones'/'zone_ipc_phases.csv'
RAIN=ROOT/'data'/'processed'/'zones'
CC=('af','cm','et','gt','ht','ke','mz','ng','so','zw')
RAW=['ipc_last_phase_stale','ipc_age_months_stale','ipc_mean_last_3_stale','ipc_delta_last_two_stale','ipc_same_season_phase','rain_anom_since_ipc_mean']
FLAGS=['ipc_history_missing_stale','ipc_two_reports_missing_stale','ipc_same_season_missing']

def monthnum(value):
    year=int(value[:4]);month=int(value[5:7]);return year*12+month-1

ipc=pd.read_csv(IPC,usecols=['fnid','year_month','ipc_phase'])
ipc['m']=ipc.year_month.map(monthnum)
history={}
for fnid,g in ipc.sort_values('m').groupby('fnid',sort=False):
    months=g.m.to_numpy(dtype=np.int32);phases=g.ipc_phase.to_numpy(dtype=np.int8)
    assert len(months)==len(np.unique(months))
    by_season=defaultdict(list)
    for m,p in zip(months,phases):by_season[int(m%12)].append((int(m),int(p)))
    history[fnid]=(months,phases,by_season)

rain_parts=[]
for cc in CC:
    p=RAIN/(cc+'_zone_chirps_monthly_clean.csv')
    d=pd.read_csv(p,usecols=['fnid','date','month','rainfall_mm'])
    d['m']=d.date.map(monthnum)
    baseline=d.loc[d.m.le(monthnum('2010-12'))].groupby(['fnid','month'],sort=False).rainfall_mm.mean().rename('normal')
    d=d.join(baseline,on=['fnid','month'])
    assert d[['rainfall_mm','normal']].notna().all().all()
    d['anom']=d.rainfall_mm-d.normal
    rain_parts.append(d[['fnid','m','anom']])
    print('rain',cc,len(d),flush=True)
rain=pd.concat(rain_parts,ignore_index=True);del rain_parts
rain_lookup={}
for fnid,g in rain.sort_values('m').groupby('fnid',sort=False):
    months=g.m.to_numpy(dtype=np.int32)
    assert np.all(np.diff(months)==1),(fnid,'nonmonthly rain')
    rain_lookup[fnid]=(int(months[0]),np.r_[0,g.anom.to_numpy(dtype=np.float64).cumsum()])
del rain

def one(fnid,forecast,target,task):
    f=monthnum(forecast);t=monthnum(target)
    cap=f-8 if not task else f-1
    months,phases,seasons=history.get(fnid,(np.array([],dtype=int),np.array([],dtype=int),{}))
    n=bisect_right(months,cap)
    if n:
        last_m=int(months[n-1]);last=float(phases[n-1]);age=float(f-last_m)
        avg=float(np.mean(phases[max(0,n-3):n]))
        delta=float(phases[n-1]-phases[n-2]) if n>=2 else np.nan
        start,cumulative=rain_lookup[fnid]
        # Sum anomalies from the month AFTER the last IPC phase to the month before forecast.
        end=f-1
        count=end-last_m
        assert count>=0 and 0<=last_m-start<len(cumulative)-1 and 0<=end-start<len(cumulative)-1
        since=float((cumulative[end-start+1]-cumulative[last_m-start+1])/count) if count else 0.0
    else:
        last_m=None;last=age=avg=delta=since=np.nan
    prior=[(m,p) for m,p in seasons.get(t%12,[]) if m<=cap]
    same=float(prior[-1][1]) if prior else np.nan
    return (last,age,avg,delta,same,since,float(n==0),float(n<2),float(not prior),
            math.sin(2*math.pi*(f%12)/12),math.cos(2*math.pi*(f%12)/12),
            math.sin(2*math.pi*(t%12)/12),math.cos(2*math.pi*(t%12)/12))

raw_frames={}
for name in ('train','validation','all_labelled','tasks'):
    frame=pd.read_csv(BASE/(name+'.csv.gz'))
    task=name=='tasks'
    values=[one(fnid,forecast,target,task) for fnid,forecast,target in frame[['fnid','forecast_date','target_month']].itertuples(index=False,name=None)]
    cols=RAW+FLAGS+['forecast_month_sin','forecast_month_cos','target_month_sin','target_month_cos']
    add=pd.DataFrame(values,columns=['numeric__'+c for c in cols])
    assert len(add)==len(frame)
    raw_frames[name]=(frame,add)
    print('features',name,len(frame),flush=True)
medians=raw_frames['train'][1][['numeric__'+x for x in RAW]].median().to_dict()
for name,(frame,add) in raw_frames.items():
    add=add.fillna(medians)
    assert np.isfinite(add.to_numpy()).all()
    merged=pd.concat([frame,add],axis=1)
    assert merged.notna().all().all()
    merged.to_csv(OUT/(name+'.csv.gz'),index=False,compression='gzip')
    print('saved',name,len(merged),len(merged.columns),flush=True)
(OUT/'manifest.json').write_text(json.dumps({'feature_count':25+len(cols),'new_features':['numeric__'+x for x in cols],'historical_ipc_rule':'train and validation use only phases at least 8 months old at forecast date; tasks use all available prior phases, which are naturally 8-23 months old','rainfall_rule':'CHIRPS monthly anomaly after latest allowed IPC phase and before forecast date, averaged over intervening months','imputation_medians_from_train':medians,'rows':{k:len(v[0]) for k,v in raw_frames.items()}},indent=2),encoding='utf-8')