"""Train XGBoost on recent and task-like stale IPC views of historical rows."""
from pathlib import Path
import json,joblib,numpy as np,pandas as pd,sys
from xgboost import XGBClassifier
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from train_tree_models import metrics,probs_xgb
HERE=Path(__file__).resolve().parent
E2=ROOT/'data'/'Model dataset'/'tree'/'ipc_history'
E3=HERE/'data'
OLD=json.loads((ROOT/'E2'/'results.json').read_text(encoding='utf-8'))
OLD_MEDIANS={k:v['median'] for k,v in json.loads((ROOT/'data'/'Model dataset'/'ipc_history_manifest.json').read_text(encoding='utf-8'))['train_fitted_statistics'].items()}
features=OLD['features']
pairs=[('ipc_last_phase','ipc_last_phase_stale'),('ipc_age_months','ipc_age_months_stale'),('ipc_mean_last_3','ipc_mean_last_3_stale'),('ipc_delta_last_two','ipc_delta_last_two_stale'),('ipc_history_missing','ipc_history_missing_stale'),('ipc_two_reports_missing','ipc_two_reports_missing_stale')]
def stale_frame(e3):
    x=e3.copy()
    for old,new in pairs:
        value=e3['numeric__'+new].copy()
        if old in OLD_MEDIANS:
            flag='numeric__ipc_two_reports_missing_stale' if old=='ipc_delta_last_two' else 'numeric__ipc_history_missing_stale'
            value=value.where(e3[flag].eq(0),OLD_MEDIANS[old])
        x['numeric__'+old]=value
    return x
recent=pd.read_csv(E2/'train.csv.gz');stale=pd.read_csv(E3/'train.csv.gz')
assert recent[['forecast_date','fnid','target_month','ipc_phase']].equals(stale[['forecast_date','fnid','target_month','ipc_phase']])
x_recent=recent[features].to_numpy(dtype=np.float32)
x_stale=stale_frame(stale)[features].to_numpy(dtype=np.float32)
y=recent.ipc_phase.to_numpy(dtype=np.int64)
inner=recent.target_month.ge('2021-02').to_numpy()
configs=[{'n_estimators':240,'max_depth':3,'learning_rate':0.05,'subsample':0.8,'colsample_bytree':0.8},
         {'n_estimators':180,'max_depth':5,'learning_rate':0.0367,'min_child_weight':2.14,'subsample':0.73,'colsample_bytree':0.80,'reg_lambda':15.33,'gamma':0.17}]
def model(params):return XGBClassifier(objective='multi:softprob',tree_method='hist',n_jobs=4,random_state=42,**params)
trials=[]
for params in configs:
    m=model(params)
    m.fit(np.concatenate([x_recent[~inner],x_stale[~inner]]),np.tile(y[~inner]-1,2))
    s=metrics(y[inner],probs_xgb(m,x_stale[inner]))
    trials.append({'params':params,'inner_stale_validation':s})
    print('inner',s['rps'],params,flush=True)
chosen=min(trials,key=lambda t:t['inner_stale_validation']['rps'])
m=model(chosen['params']);m.fit(np.concatenate([x_recent,x_stale]),np.tile(y-1,2))
joblib.dump(m,HERE/'augmented_validation_model.joblib',compress=3)
valid=pd.read_csv(E3/'validation.csv.gz');vx=stale_frame(valid)[features].to_numpy(dtype=np.float32)
p=probs_xgb(m,vx);score=metrics(valid.ipc_phase.to_numpy(dtype=np.int64),p)
pd.DataFrame({'forecast_date':valid.forecast_date,'fnid':valid.fnid,'target_month':valid.target_month,'true_phase':valid.ipc_phase,**{f'p{i}':p[:,i-1] for i in range(1,6)}}).to_csv(HERE/'augmented_validation_predictions.csv.gz',index=False)
(HERE/'augmented_results.json').write_text(json.dumps({'method':'recent plus stale feature augmentation','selection':'inner stale RPS','trials':trials,'chosen_params':chosen['params'],'stale_validation':score,'feature_count':len(features)},indent=2),encoding='utf-8')
print('STALE VALIDATION',score,flush=True)
if score['rps'] < 0.049798546139460304:
    recent_all=pd.read_csv(E2/'all_labelled.csv.gz');stale_all=pd.read_csv(E3/'all_labelled.csv.gz')
    ax=np.concatenate([recent_all[features].to_numpy(dtype=np.float32),stale_frame(stale_all)[features].to_numpy(dtype=np.float32)])
    ay=np.tile(recent_all.ipc_phase.to_numpy(dtype=np.int64)-1,2)
    final=model(chosen['params']);final.fit(ax,ay)
    joblib.dump(final,HERE/'augmented_final_model.joblib',compress=3)
    task=pd.read_csv(E3/'tasks.csv.gz')
    tp=probs_xgb(final,stale_frame(task)[features].to_numpy(dtype=np.float32))
    out=task[['forecast_date','fnid','target_month']].copy()
    for i in range(1,6):out[f'p{i}']=tp[:,i-1]
    out.to_csv(HERE/'augmented_forecasts.csv',index=False)
    print('SAVED FINAL AUGMENTED MODEL',flush=True)