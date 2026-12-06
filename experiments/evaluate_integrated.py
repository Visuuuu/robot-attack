"""Repeatable D2 evaluation; retain successes AND failures in CSV/JSON."""
import argparse, contextlib, csv, json, os
from pathlib import Path
from collections import defaultdict
from scenarios.case_d import run_integrated_case_d


def evaluate_integrated(seeds=20, output='outputs/integrated_results.json'):
    rows=[]
    groups=[(r,c,k,f,'near',fault) for r,c in [(7,7),(9,9),(8,10)]
            for k,f in [(5,1),(7,2),(10,3)]
            for fault in ('baseline','silent','duplicate','delay','transient_loss','within_budget_crash','contention')]
    groups += [(9,9,k,f,'random','baseline') for k,f in [(5,1),(7,2),(10,3)]]
    groups += [(7,7,5,1,'near',fault) for fault in ('early','loss','crash')]
    with open(os.devnull,'w') as sink:
        for r,c,k,f,layout,fault in groups:
            for seed in range(seeds):
                with contextlib.redirect_stdout(sink):
                    _,_,_,out=run_integrated_case_d(seed,r,c,k,f,layout,fault)
                rows.append(out)
            print(f"Completed {r}x{c} k={k} f={f} {layout}/{fault}",flush=True)
    summary={}
    buckets=defaultdict(list)
    for row in rows: buckets[f"{row['layout']}/{row['fault']}"] .append(row)
    for name,items in buckets.items():
        summary[name]={'runs':len(items),'passed':sum(x['success'] for x in items),
                       'safe_authorizations':sum(x['protocol_safety'] for x in items),
                       'post_commit_moves':sum(x['post_commit_moves'] for x in items),
                       'yield_moves':sum(x['yield_moves'] for x in items),
                       'physical_denials':sum(x['move_denials'] for x in items),
                       'mean_moves':round(sum(x['moves'] for x in items)/len(items),3),
                       'mean_time':round(sum(x['time'] for x in items)/len(items),3),
                       'mean_messages':round(sum(x['messages'] for x in items)/len(items),3)}
        print(f"{name:29} completion {summary[name]['passed']:4}/{len(items):4} | safety audit {summary[name]['safe_authorizations']}/{len(items)}")
    report={'scope':'Conditional Case D; known authenticated membership, bounded reliable startup and limited fault scenarios; not full PBFT or universal physical defense.', 'summary':summary,'trials':rows}
    path=Path(output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    fields=[key for key in rows[0] if key not in ('positions','statuses','note')]
    with path.with_suffix('.csv').open('w',newline='',encoding='utf-8') as fp:
        writer=csv.DictWriter(fp,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    print('Saved',path,'and',path.with_suffix('.csv'))
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--seeds',type=int,default=20);parser.add_argument('--output',default='outputs/integrated_results.json');args=parser.parse_args()
    if not 1<=args.seeds<=100:parser.error('seeds must be 1..100')
    evaluate_integrated(args.seeds,args.output)
