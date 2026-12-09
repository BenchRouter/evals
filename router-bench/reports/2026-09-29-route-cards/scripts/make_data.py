import json,glob,os
from paths import DATA, TASKS
D=str(DATA)
orm={x['id']:x['pricing'] for x in json.load(open(D+'/openrouter_models.json'))['data']}
tasks={}
for t in glob.glob(str(TASKS/'*'/'task.json')):
    j=json.load(open(t)); tasks[j['route_id'].split('/')[-1] if j.get('route_id') else '']=j
out=[]
for f in sorted(glob.glob(D+'/catalog_*.json')):
    r=os.path.basename(f)[8:-5]; d=json.load(open(f)); s=json.load(open(f'{D}/show_{r}.json'))['route']
    ve=d['view_evidence'][0]; t=ve['tests']
    cat={c['id']:c for c in d['catalog']}
    oc={o['model']:o for o in d['outcomes']['model_outcomes']}
    models=[]
    for m,v in t.items():
        if v.get('actual_cost_usd') is None or not v.get('cases'): continue
        p=orm.get(m,{})
        lp=None
        try: lp=(v['prompt_tokens']*float(p['prompt'])+v['completion_tokens']*float(p['completion']))/v['cases']
        except Exception: pass
        models.append(dict(model=m,pass_rate=v['pass_rate'],cases=v['cases'],cost_call=v['actual_cost_usd']/v['cases'],
            lat_p50=v.get('avg_latency_ms'),lat_p95=v.get('p95_latency_ms'),prompt_tokens=v['prompt_tokens'],completion_tokens=v['completion_tokens'],
            cached_prompt_tokens=v.get('cached_prompt_tokens'),list_cost_call=lp,price_in=p.get('prompt'),price_out=p.get('completion'),
            completeness=v.get('completeness'),outcome=oc.get(m,{}).get('outcome_code'),eligible_rank=oc.get(m,{}).get('eligible_rank')))
    task=tasks.get(r)
    out.append(dict(route=r,name=s['name'],title=task['title'] if task else r,level=task['complexity_level'] if task else None,
        tier=task['complexity_tier'] if task else None,tier_name=task['complexity_tier_name'] if task else None,
        incumbent=d['baseline_model'],best=d['best_model'],eligible_stack=d['outcomes']['eligible_stack'],
        result_set=ve['result_set_id'],models=models,runtime=s.get('runtime')))
json.dump(out,open(D+'/routes_data.json','w'),indent=1)
for o in out:
    m={x['model']:x for x in o['models']}; i=m[o['incumbent']]; b=m[o['best']]
    print(o['route'],len(o['models']),round(i['cost_call']/b['cost_call'],1),round(i['lat_p50']/b['lat_p50'],2), 'list:',i['list_cost_call'] and round(i['list_cost_call']/b['list_cost_call'],1), sum(1 for x in o['models'] if x['pass_rate']==1))

# headline_numbers.csv: one row per route, complexity order
import csv
rows=[]
for o in sorted(out,key=lambda o:o['level']):
    m={x['model']:x for x in o['models']}; i=m[o['incumbent']]; b=m[o['best']]
    rows.append(dict(level=o['level'],route=o['route'],best=o['best'],inc_cost_per_1M_calls=round(i['cost_call']*1e6,2),best_cost_per_1M_calls=round(b['cost_call']*1e6,2),
      cheaper_x=round(i['cost_call']/b['cost_call'],1),inc_p50_ms=i['lat_p50'],best_p50_ms=b['lat_p50'],faster_x=round(i['lat_p50']/b['lat_p50'],2),
      inc_pass=f"{round(i['pass_rate']*i['cases'])}/{i['cases']}",best_pass=f"{round(b['pass_rate']*b['cases'])}/{b['cases']}",
      list_price_cheaper_x=round(i['list_cost_call']/b['list_cost_call'],1),models_evaluated=len(o['models']),result_set=o['result_set']))
with open(os.path.join(os.path.dirname(D),'headline_numbers.csv'),'w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
