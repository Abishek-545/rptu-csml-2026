"""Bayesian/TPE optimization of E2 XGBoost using expanding chronological folds."""
from pathlib import Path
import json,sys,joblib
import numpy as np,pandas as pd,optuna
from xgboost import XGBClassifier
TREES=Path(__file__).resolve().parents[1]
PROJECT=TREES.parents[1]
sys.path.insert(0,str(TREES))
from train_tree_models import metrics,probs_xgb
DATA=PROJECT/'data'/'Model dataset'/'tree'/'ipc_history'
OUT=Path(__file__).resolve().parent/'BO';OUT.mkdir(exist_ok=True)
train=pd.read_csv(DATA/'train.csv.gz');valid=pd.read_csv(DATA/'validation.csv.gz')
features=[c for c in train if c.startswith(('numeric__','categories__'))]
x=train[features].to_numpy(dtype=np.float32);y=train.ipc_phase.to_numpy(dtype=np.int64)
folds=[]
for train_end,val_start,val_end in [('2019-10','2020-02','2021-10'),('2021-10','2022-02','2022-10')]:
    fit=train.target_month.le(train_end).to_numpy()
    test=train.target_month.between(val_start,val_end).to_numpy()
    assert fit.sum()>0 and test.sum()>0 and not (fit&test).any()
    folds.append((fit,test,train_end,val_start,val_end))

def make_model(params):
    return XGBClassifier(objective='multi:softprob',tree_method='hist',n_jobs=4,random_state=42,**params)

def objective(trial):
    params={'n_estimators':trial.suggest_int('n_estimators',120,450,step=30),
            'max_depth':trial.suggest_int('max_depth',2,7),
            'learning_rate':trial.suggest_float('learning_rate',0.02,0.18,log=True),
            'min_child_weight':trial.suggest_float('min_child_weight',1,12),
            'subsample':trial.suggest_float('subsample',0.7,1.0),
            'colsample_bytree':trial.suggest_float('colsample_bytree',0.7,1.0),
            'reg_lambda':trial.suggest_float('reg_lambda',0.1,20,log=True),
            'gamma':trial.suggest_float('gamma',0,3)}
    scores=[]
    for fit,test,*_ in folds:
        model=make_model(params)
        model.fit(x[fit],y[fit]-1)
        p=probs_xgb(model,x[test])
        scores.append(metrics(y[test],p)['rps'])
    trial.set_user_attr('fold_rps',scores)
    return float(np.mean(scores))

study=optuna.create_study(direction='minimize',sampler=optuna.samplers.TPESampler(seed=42,n_startup_trials=8),storage='sqlite:///'+str((OUT/'study.db').as_posix()),study_name='e2_xgb_time_folds',load_if_exists=True)
if not study.trials:
    study.enqueue_trial({'n_estimators':240,'max_depth':3,'learning_rate':0.05,'min_child_weight':1.0,'subsample':0.8,'colsample_bytree':0.8,'reg_lambda':1.0,'gamma':0.0})
study.optimize(objective,n_trials=max(0,24-sum(t.state==optuna.trial.TrialState.COMPLETE for t in study.trials)),show_progress_bar=False)
study.trials_dataframe().to_csv(OUT/'trials.csv',index=False)
params=study.best_params
model=make_model(params);model.fit(x,y-1)
vx=valid[features].to_numpy(dtype=np.float32);vy=valid.ipc_phase.to_numpy(dtype=np.int64)
vp=probs_xgb(model,vx);score=metrics(vy,vp)
joblib.dump(model,OUT/'validation_model.joblib',compress=3)
pd.DataFrame({'forecast_date':valid.forecast_date,'fnid':valid.fnid,'target_month':valid.target_month,'true_phase':vy,**{f'p{i}':vp[:,i-1] for i in range(1,6)}}).to_csv(OUT/'validation_predictions.csv.gz',index=False)
all_=pd.read_csv(DATA/'all_labelled.csv.gz');task=pd.read_csv(DATA/'tasks.csv.gz')
final=make_model(params);final.fit(all_[features].to_numpy(dtype=np.float32),all_.ipc_phase.to_numpy(dtype=np.int64)-1)
joblib.dump(final,OUT/'final_model.joblib',compress=3)
tp=probs_xgb(final,task[features].to_numpy(dtype=np.float32))
sub=task[['forecast_date','fnid','target_month']].copy()
for i in range(1,6):sub[f'p{i}']=tp[:,i-1]
sub.to_csv(OUT/'forecasts.csv',index=False)
report={'method':'Optuna TPE (Bayesian-style sequential optimization)','trials':len(study.trials),'folds':[{'train_through':a,'validate_from':b,'validate_through':c} for _,_,a,b,c in folds],'best_params':params,'mean_inner_rps':study.best_value,'fold_rps':study.best_trial.user_attrs['fold_rps'],'held_out_validation':score,'feature_count':len(features),'final_label_rows':len(all_),'task_rows':len(task)}
(OUT/'results.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
(OUT/'model.yaml').write_text('team: 3C-rainfall\ndata_sources: CHIRPS rainfall and historical FEWS NET current situations\nmethod: XGBoost with Optuna TPE tuning on chronological folds\nuses_fewsnet_projections: no\nnotes: Model trained only on labels through October 2024; phase 5 probability floored at 0.001 and probabilities renormalized.\n',encoding='utf-8')
print('BEST',json.dumps(report,indent=2),flush=True)