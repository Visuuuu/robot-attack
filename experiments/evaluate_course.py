"""Reproduce the course-scope extension experiments; retain every outcome."""
import argparse, contextlib, csv, io, json
from pathlib import Path
from scenarios.abc import run_configurable_case
from scenarios.case_d import run_integrated_case_d


def evaluate(seeds=(0,1,17)):
    results=[]
    for case in 'ABC':
        for rows,cols,k in ((7,7,4),(8,10,6),(9,9,7),(11,7,10)):
            for seed in seeds:
                with contextlib.redirect_stdout(io.StringIO()):
                    *_,out=run_configurable_case(case,seed,rows,cols,k)
                results.append(dict(out,mode=case))
    for fault in ('course','course_loss','course_restart'):
        for k,f in ((5,1),(7,2),(10,3)):
            for seed in seeds:
                with contextlib.redirect_stdout(io.StringIO()):
                    *_,out=run_integrated_case_d(seed,9,9,k,f,fault=fault)
                results.append(dict(out,mode=fault))
    return results


def main():
    p=argparse.ArgumentParser();p.add_argument('--seeds',type=int,nargs='+',default=[0,1,17]);p.add_argument('--output',default='outputs/course_results');a=p.parse_args()
    results=evaluate(a.seeds)
    for mode in sorted({r['mode'] for r in results}):
        subset=[r for r in results if r['mode']==mode]
        print(f"{mode}: completed {sum(r['success'] for r in subset)}/{len(subset)}; safety audit {sum(r['protocol_safety'] for r in subset)}/{len(subset)}")
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    Path(a.output+'.json').write_text(json.dumps(results,indent=2))
    keys=sorted({k for r in results for k,v in r.items() if not isinstance(v,(dict,list,tuple))})
    with open(a.output+'.csv','w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=keys,extrasaction='ignore');writer.writeheader();writer.writerows(results)
    print(f'Wrote {a.output}.json and {a.output}.csv')

if __name__=='__main__':main()
