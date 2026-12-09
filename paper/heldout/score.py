import json,os,re,sys,concurrent.futures as cf,urllib.request,time
K=[l.split('=',1)[1].strip().strip('"') for l in open('/home/box/.config/benchrouter/router-bench.env') if l.startswith('OPENROUTER_API_KEY=')][0]
W={}
for m in re.finditer(r'^## \[([^\]]+)\].*Best: (\S+)',open('v2.md').read(),re.M): W[m.group(1)]=m.group(2)
W['cart-total']='anthropic/claude-haiku-5.5'
INC='google/gemini-3.8-flash'
COST=[0.0]
def call(model,body):
    b=dict(body);b['model']=model;b['usage']={'include':True}
    for t in range(4):
        try:
            r=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(b).encode(),{'Authorization':'Bearer '+K,'Content-Type':'application/json'})
            d=json.load(urllib.request.urlopen(r,timeout=180))
            COST[0]+=d.get('usage',{}).get('cost',0) or 0
            return d['choices'][0]['message'].get('content') or ''
        except Exception as e:
            err=str(e); time.sleep(3*(t+1))
    return 'ERROR: '+err
def get(o,p):
    for k in p: o=o[k]
    return o
def eq(a,b):
    if isinstance(a,(int,float)) and isinstance(b,(int,float)) and not isinstance(a,bool) and not isinstance(b,bool): return abs(a-b)<1e-9
    return a==b
def score(sc,case,out):
    if sc['builtin']=='field_match@1':
        try: o=json.loads(out)
        except Exception: return False,'not JSON'
        ref=case.get('reference_output') if sc['params'].get('expected','reference')=='reference' else case.get('scorer_metadata')
        for f in sc['params']['fields']:
            p=f['path'] if isinstance(f,dict) else [f]
            try: a=get(o,p)
            except Exception: return False,f'missing {p}'
            if not eq(a,get(ref,p)): return False,f'{p}: {a!r} != {get(ref,p)!r}'
        return True,''
    j=sc['params']['judge_model']; crit=sc['params'].get('criteria','')
    msgs=case['input']['messages'] if 'input' in case else case['messages']
    prompt=f"You are grading a model output.\nCriteria: {crit or 'Pass if the candidate is at least as good as the reference.'}\n\nRequest:\n{json.dumps(msgs)}\n\nReference output:\n{json.dumps(case.get('reference_output'))}\n\nCandidate output:\n{out}\n\nReply only with JSON {{\"pass\": true|false, \"reason\": \"...\"}}"
    r=call(j,{'messages':[{'role':'user','content':prompt}],'response_format':{'type':'json_object'}})
    try: v=json.loads(re.sub(r'^```(json)?|```$','',r.strip()));return bool(v['pass']),v.get('reason','')
    except Exception: return False,'judge unparsable: '+r[:100]
def run(slug,model,case):
    body=dict(case['input'] if 'input' in case else {'messages':case['messages']})
    out=call(model,body); ok,why=score(A[slug]['scorer'],case,out)
    return slug,model,case.get('id'),ok,why,out[:300]
A={}
jobs=[]
for f in sorted(os.listdir('args')):
    s=f[:-5];A[s]=json.load(open('args/'+f))
    for m in (W[s],INC):
        for c in A[s]['cases']: jobs.append((s,m,c))
print(len(jobs),'calls',file=sys.stderr)
R=[]
with cf.ThreadPoolExecutor(24) as ex:
    for r in ex.map(lambda j:run(*j),jobs): R.append(r)
json.dump({'rows':R,'cost':COST[0],'winners':W},open('heldout-raw.json','w'),indent=1)
print('cost',COST[0])
