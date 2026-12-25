"""Compare stale-aware E3 tree models and produce benchmark-format task forecasts."""
from pathlib import Path
import json,joblib,numpy as np,pandas as pd
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from train_tree_models import metrics,probs,probs_xgb
OUT=Path(__file__).resolve().parent
DATA=OUT/'data'
train=pd.read_csv(DATA/'train.csv.gz');valid=pd.read_csv(DATA/'validation.csv.gz')
all_=pd.read_csv(DATA/'all_labelled.csv.gz');tasks=pd.read_csv(DATA/'tasks.csv.gz')
base=[c for c in train if c.startswith(('numeric__','categories__'))][:25]
stale=[c for c in train if c.startswith('numeric__ipc_') and c.endswith('_stale')]
stale+=['numeric__ipc_history_missing_stale','numeric__ipc_two_reports_missing_stale']
stale=list(dict.fromkeys(stale))
full=[c for c in train if c.startswith(('numeric__','categories__'))]
assert len(base)==25 and len(full)==38 and len(stale)==6
short=base+stale
assert len(short)==31
inner=train.target_month.ge('2021-02').to_numpy()
results={};models={}

def make(kind,params):
    if kind=='xgboost':return XGBClassifier(objective='multi:softprob',tree_method='hist',n_jobs=4,random_state=42,**params)
    if kind=='lightgbm':return LGBMClassifier(objective='multiclass',verbosity=-1,n_jobs=4,random_state=42,**params)
    return RandomForestClassifier(n_estimators=120,n_jobs=4,random_state=42,class_weight='balanced_subsample',**params)

def fit(kind,model,x,y):model.fit(x,y-1 if kind=='xgboost' else y)
def predict(kind,model,x):return probs_xgb(model,x) if kind=='xgboost' else probs(model,x)

candidates={
 'xgboost_stale_only':('xgboost',short,[{'n_estimators':240,'max_depth':3,'learning_rate':0.05,'subsample':0.8,'colsample_bytree':0.8},
                                         {'n_estimators':180,'max_depth':5,'learning_rate':0.0367,'min_child_weight':2.14,'subsample':0.73,'colsample_bytree':0.80,'reg_lambda':15.33,'gamma':0.17}]),
 'xgboost_full':('xgboost',full,[{'n_estimators':240,'max_depth':3,'learning_rate':0.05,'subsample':0.8,'colsample_bytree':0.8},
                                 {'n_estimators':180,'max_depth':5,'learning_rate':0.0367,'min_child_weight':2.14,'subsample':0.73,'colsample_bytree':0.80,'reg_lambda':15.33,'gamma':0.17}]),
 'lightgbm_full':('lightgbm',full,[{'n_estimators':250,'learning_rate':0.05,'num_leaves':15,'min_child_samples':60,'colsample_bytree':0.8,'subsample':0.8,'subsample_freq':1},
                                    {'n_estimators':400,'learning_rate':0.03,'num_leaves':31,'min_child_samples':100,'colsample_bytree':0.8,'subsample':0.8,'subsample_freq':1}]),
 'random_forest_full':('random_forest',full,[{'max_depth':12,'min_samples_leaf':8}])
}
for label,(kind,features,grid) in candidates.items():
    x=train[features].to_numpy(dtype=np.float32);vx=valid[features].to_numpy(dtype=np.float32)
    y=train.ipc_phase.to_numpy(dtype=np.int64);vy=valid.ipc_phase.to_numpy(dtype=np.int64)
    trials=[]
    for params in grid:
        m=make(kind,params);fit(kind,m,x[~inner],y[~inner])
        score=metrics(y[inner],predict(kind,m,x[inner]))
        trials.append({'params':params,'inner_time_validation':score})
        print(label,'inner',score['rps'],params,flush=True)
    chosen=min(trials,key=lambda t:t['inner_time_validation']['rps'])
    m=make(kind,chosen['params']);fit(kind,m,x,y)
    p=predict(kind,m,vx);score=metrics(vy,p)
    joblib.dump(m,OUT/(label+'_validation_model.joblib'),compress=3)
    pd.DataFrame({'forecast_date':valid.forecast_date,'fnid':valid.fnid,'target_month':valid.target_month,'true_phase':vy,**{f'p{i}':p[:,i-1] for i in range(1,6)}}).to_csv(OUT/(label+'_validation_predictions.csv.gz'),index=False)
    results[label]={'kind':kind,'features':features,'trials':trials,'chosen_params':chosen['params'],'validation':score}
    print(label,'VALIDATION',score['rps'],score['accuracy'],flush=True)
# Existing E2 model, evaluated with task-like stale IPC on the same validation rows.
old_report=json.loads((ROOT/'E2'/'results.json').read_text(encoding='utf-8'))
OLD_MEDIANS={k:v['median'] for k,v in json.loads((ROOT/'data'/'Model dataset'/'ipc_history_manifest.json').read_text(encoding='utf-8'))['train_fitted_statistics'].items()}
old_features=old_report['features']
old_frame=valid.copy()
for old,new in [('ipc_last_phase','ipc_last_phase_stale'),('ipc_age_months','ipc_age_months_stale'),('ipc_mean_last_3','ipc_mean_last_3_stale'),('ipc_delta_last_two','ipc_delta_last_two_stale'),('ipc_history_missing','ipc_history_missing_stale'),('ipc_two_reports_missing','ipc_two_reports_missing_stale')]:
    value=valid['numeric__'+new].copy()
    if old in OLD_MEDIANS:
        flag='numeric__ipc_two_reports_missing_stale' if old=='ipc_delta_last_two' else 'numeric__ipc_history_missing_stale'
        value=value.where(valid[flag].eq(0),OLD_MEDIANS[old])
    old_frame['numeric__'+old]=value
old=joblib.load(ROOT/'E2'/'xgboost_train_model.joblib')
op=probs_xgb(old,old_frame[old_features].to_numpy(dtype=np.float32))
old_score=metrics(valid.ipc_phase.to_numpy(dtype=np.int64),op)
results['e2_stale_inference']={'validation':old_score}
print('E2 STALE VALIDATION',old_score['rps'],flush=True)
winner=min(candidates,key=lambda k:results[k]['validation']['rps'])
kind,features,_=candidates[winner]
final=make(kind,results[winner]['chosen_params'])
fit(kind,final,all_[features].to_numpy(dtype=np.float32),all_.ipc_phase.to_numpy(dtype=np.int64))
joblib.dump(final,OUT/'final_model.joblib',compress=3)
tp=predict(kind,final,tasks[features].to_numpy(dtype=np.float32))
submission=tasks[['forecast_date','fnid','target_month']].copy()
for i in range(1,6):submission[f'p{i}']=tp[:,i-1]
submission.to_csv(OUT/'forecasts.csv',index=False)
(OUT/'model.yaml').write_text('team: 3C-rainfall\ndata_sources: CHIRPS rainfall and historical FEWS NET current situations\nmethod: '+winner+' with task-like stale IPC history\nuses_fewsnet_projections: no\nnotes: Historical IPC inputs for training/validation were masked to at least 8 months before forecast; phase 5 probability floored at 0.001 and probabilities renormalized.\n',encoding='utf-8')
report={'experiment':'E3 stale-aware feature/model study','selection_metric':'validation RPS, lower is better','inner_split':'train rounds before 2021-02 vs 2021-02 to 2022-10','validation_period':'2023-02 to 2024-10','results':results,'winner':winner,'final_fit_rows':len(all_),'task_rows':len(tasks)}
(OUT/'results.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('WINNER',winner,'TASKS',len(tasks),flush=True)