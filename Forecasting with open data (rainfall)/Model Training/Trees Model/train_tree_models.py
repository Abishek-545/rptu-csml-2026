from pathlib import Path
import json, joblib, numpy as np, pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score,precision_recall_fscore_support,log_loss
from xgboost import XGBClassifier

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]
DATA=PROJECT/'data'/'Model dataset'/'tree'
EPS=0.001

def probs(model,x):
    raw=model.predict_proba(x)
    p=np.full((len(raw),5),EPS,dtype=np.float64)
    for i,c in enumerate(model.classes_): p[:,int(c)-1]=raw[:,i]
    p=np.maximum(p,EPS);p/=p.sum(axis=1,keepdims=True)
    return p

def metrics(y,p):
    pred=p.argmax(axis=1)+1
    cumulative=np.cumsum(p,axis=1)[:,:4]
    truth=(y[:,None]<=np.arange(1,5)[None,:]).astype(float)
    pr,re,f1,_=precision_recall_fscore_support(y,pred,labels=[1,2,3,4],average='macro',zero_division=0)
    return {'rps':float(np.mean(np.mean((cumulative-truth)**2,axis=1))),
            'log_score':float(log_loss(y,p,labels=[1,2,3,4,5])),
            'brier_crisis_3plus':float(np.mean((p[:,2:].sum(axis=1)-(y>=3))**2)),
            'accuracy':float(accuracy_score(y,pred)),'macro_precision':float(pr),
            'macro_recall':float(re),'macro_f1':float(f1)}

def candidate(kind,params):
    if kind=='random_forest':return RandomForestClassifier(n_estimators=100,n_jobs=4,random_state=42,class_weight='balanced_subsample',**params)
    return XGBClassifier(n_estimators=240,objective='multi:softprob',num_class=5,tree_method='hist',n_jobs=4,random_state=42,**params)

GRID={
 'random_forest':[{'max_depth':12,'min_samples_leaf':8},{'max_depth':18,'min_samples_leaf':5},{'max_depth':24,'min_samples_leaf':3}],
 'xgboost':[{'max_depth':3,'learning_rate':0.05,'subsample':0.8,'colsample_bytree':0.8},
            {'max_depth':5,'learning_rate':0.05,'subsample':0.8,'colsample_bytree':0.8},
            {'max_depth':4,'learning_rate':0.1,'subsample':0.9,'colsample_bytree':0.9}]
}

def run(version,sub):
    folder=DATA/sub if sub else DATA
    out=ROOT/version;out.mkdir(exist_ok=True)
    train=pd.read_csv(folder/'train.csv.gz');valid=pd.read_csv(folder/'validation.csv.gz')
    features=[c for c in train if c.startswith(('numeric__','categories__'))]
    assert features==[c for c in valid if c.startswith(('numeric__','categories__'))]
    x=train[features].to_numpy(dtype=np.float32);y=train.ipc_phase.to_numpy(dtype=np.int64)
    vx=valid[features].to_numpy(dtype=np.float32);vy=valid.ipc_phase.to_numpy(dtype=np.int64)
    inner=train.target_month.ge('2021-02').to_numpy()
    assert not inner.all() and inner.any()
    # XGBoost requires zero-based class labels; adapter below maps back to IPC phases.
    findings=[];best={}
    for kind,grid in GRID.items():
        selected=None
        for params in grid:
            model=candidate(kind,params)
            model.fit(x[~inner],y[~inner]-1 if kind=='xgboost' else y[~inner])
            p=probs_xgb(model,x[inner]) if kind=='xgboost' else probs(model,x[inner])
            score=metrics(y[inner],p)
            findings.append({'model':kind,'params':params,'inner_time_validation':score})
            print(version,kind,params,'inner_rps',score['rps'],flush=True)
            if selected is None or score['rps']<selected[0]:selected=(score['rps'],params)
        params=selected[1]
        model=candidate(kind,params)
        model.fit(x,y-1 if kind=='xgboost' else y)
        p=probs_xgb(model,vx) if kind=='xgboost' else probs(model,vx)
        score=metrics(vy,p)
        best[kind]={'params':params,'validation':score}
        joblib.dump(model,out/(kind+'_train_model.joblib'),compress=3)
        pd.DataFrame({'forecast_date':valid.forecast_date,'fnid':valid.fnid,'target_month':valid.target_month,'true_phase':vy,**{f'p{i}':p[:,i-1] for i in range(1,6)}}).to_csv(out/(kind+'_validation_predictions.csv.gz'),index=False)
        print(version,kind,'validation',score,flush=True)
    winner=min(best,key=lambda kind:best[kind]['validation']['rps'])
    all_=pd.read_csv(folder/'all_labelled.csv.gz');tasks=pd.read_csv(folder/'tasks.csv.gz')
    assert features==[c for c in all_ if c.startswith(('numeric__','categories__'))]==[c for c in tasks if c.startswith(('numeric__','categories__'))]
    final=candidate(winner,best[winner]['params'])
    final.fit(all_[features].to_numpy(dtype=np.float32),all_.ipc_phase.to_numpy(dtype=np.int64)-1 if winner=='xgboost' else all_.ipc_phase.to_numpy(dtype=np.int64))
    joblib.dump(final,out/'final_model.joblib',compress=3)
    tp=probs_xgb(final,tasks[features].to_numpy(dtype=np.float32)) if winner=='xgboost' else probs(final,tasks[features].to_numpy(dtype=np.float32))
    submission=tasks[['forecast_date','fnid','target_month']].copy()
    for i in range(1,6):submission[f'p{i}']=tp[:,i-1]
    submission.to_csv(out/'forecasts.csv',index=False)
    (out/'model.yaml').write_text(f'team: 3C-rainfall\ndata_sources: CHIRPS rainfall'+(' and historical FEWS NET current situations' if sub else '')+f'\nmethod: {winner} with chronological tuning\nuses_fewsnet_projections: no\nnotes: Model trained only on labels through October 2024; phase 5 probability floored at {EPS} and probabilities renormalized.\n',encoding='utf-8')
    counts=np.bincount(y,minlength=6)[1:6].astype(float)
    baseline_prob=np.maximum(counts/counts.sum(),EPS);baseline_prob/=baseline_prob.sum()
    baseline=metrics(vy,np.repeat(baseline_prob[None,:],len(vy),axis=0))
    report={'version':version,'features':features,'target':'ipc_phase','inner_split':'train rounds before 2021-02 vs 2021-02 through 2022-10','validation':'2023-02 through 2024-10','selection_metric':'RPS, lower is better','candidates':findings,'selected_per_model':best,'overall_winner':winner,'task_rows':len(tasks),'global_phase_frequency_baseline_validation':baseline,'macro_metrics_note':'Macro precision, recall and F1 average observed IPC classes 1-4; phase 5 has no validation support.'}
    (out/'results.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(version,'winner',winner,'task_rows',len(tasks),flush=True)

def probs_xgb(model,x):
    raw=model.predict_proba(x)
    p=np.full((len(raw),5),EPS,dtype=np.float64)
    for i,c in enumerate(model.classes_):p[:,int(c)]=raw[:,i]
    p=np.maximum(p,EPS);p/=p.sum(axis=1,keepdims=True)
    return p

if __name__=='__main__':
    run('E1','')
    run('E2','ipc_history')