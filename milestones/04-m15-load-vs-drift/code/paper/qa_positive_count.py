import json,glob,statistics as st
a=json.load(open('results_v110/aggregate.json'))
for ds in ['ds003523','ds004117']:
    valid=[s for s,v in a[ds]['per_subject'].items() if v['valid']]
    for cv in ['shuffled','blockpair']:
        v=[]
        for s in valid:
            xs=[json.load(open(f)) for f in sorted(glob.glob(f'formal_v110/{ds}/{s}_*.json'))]
            xs=[d['auc'][f'delta|{cv}'] for d in xs if not d.get('drop_run') and d['status']=='done']
            v.append(sum(xs)/len(xs))
        print(ds,cv,'n',len(v),'mean %.3f'%st.mean(v),'pos',sum(x>0 for x in v),'sd %.3f'%st.stdev(v))
