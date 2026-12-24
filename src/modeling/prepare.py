"""Stage 1: validate input and freeze split assignments without inspecting test scores."""
from .core import *


def main():
    d,c,m=load_release(); OUT.mkdir(parents=True,exist_ok=True)
    s=make_split(d,c['seed'],c['test_size'],c['cv_folds'])
    p=OUT/'split_assignments.csv'
    if p.exists():
        old=pd.read_csv(p,dtype={ID:str,GROUP:str}); require(old.equals(s),'Existing split differs; preserve it and investigate')
    else: s.to_csv(p,index=False,lineterminator='\n')
    dev=s[s.split=='development']; test=s[s.split=='test']
    report={'dataset_version':c['dataset_version'],'rows':len(d),'development_rows':len(dev),'test_rows':len(test),'groups':int(d[GROUP].nunique()),'cross_split_groups':len(set(dev[GROUP])&set(test[GROUP])),'fold_counts':{str(k):int(v) for k,v in dev.cv_fold.value_counts().sort_index().items()},'fingerprint':fingerprint(),'source_qa':m['source_qa']}
    write_json(OUT/'split_summary.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='fingerprint'},ensure_ascii=False,indent=2))

if __name__=='__main__': main()
