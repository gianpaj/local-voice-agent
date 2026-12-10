#!/usr/bin/env python3
"""Run the frozen companion/support suite against the official 3B Q8_0 GGUF.

Requires the original prepared suite (vendor + Python dependencies). All candidate
inference is local. The unchanged subscription-backed CLI judge/customer is
external. Refuses existing outcome directories and never retries scored cases.
"""
import argparse, copy, csv, hashlib, json, os, re, signal, socket, subprocess, sys, threading, time
from pathlib import Path
import requests

parser=argparse.ArgumentParser()
parser.add_argument('--suite-root',type=Path,required=True)
parser.add_argument('--output-root',type=Path,required=True)
parser.add_argument('--weights',type=Path,required=True)
parser.add_argument('--runtime',type=Path,required=True)
parser.add_argument('--cuda-lib',type=Path,required=True)
args=parser.parse_args()
ROOT=args.suite_root.resolve()
WORK=args.output_root.resolve()
RUN=WORK/'run'
sys.path.insert(0,str(ROOT))
import run_qwen_eq as ownership
import nanbeige_provider as provider
from codex_cli_judge import save
from candidate_failure import CandidateFailure
provider.MODEL='nanbeige-4.3-3b-q8_0'
provider.BASE='http://127.0.0.1:8083'
ENV=dict(os.environ,LD_LIBRARY_PATH=str(args.runtime)+':'+str(args.cuda_lib))
RUNTIME_VERSION=subprocess.check_output([str(args.runtime/'llama-server'),'--version'],stderr=subprocess.STDOUT,env=ENV,text=True).strip()


def phase(value,**extra):
    save(RUN/'progress.json',{'phase':value,'updated_at':ownership.now(),**extra})
    print(value,extra,flush=True)


def monitor(stop):
    with (RUN/'resources.csv').open('w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['utc','gpu_used_mib','gpu_free_mib','host_available_kib'])
        while not stop.is_set():
            v=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free','--format=csv,noheader,nounits'],text=True).strip().split(',')
            available=next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:'))
            writer.writerow([ownership.now(),*[int(x) for x in v],int(available)])
            stream.flush()
            stop.wait(2)


def run_eq():
    target=RUN/'eq10';(target/'scenarios').mkdir(parents=True);(target/'calls').mkdir()
    ownership.RUN=target
    fixture=json.loads((ROOT/'fixtures/eq10.json').read_text())
    api=provider.EQAPI(target)
    rows=[]
    phase('eq_collection',finished=0,expected=10)
    for case in fixture['scenarios']:
        api.case,api.stage=case['id'],'dialogue'
        task=ownership.PersistedTask(case['id'],case['prompts'],fixture['debrief_prompt'],0,
            provider.MODEL+'-eq10',fixture['master_prompt'])
        task.run_scenario({'test':api},None,None,provider.MODEL)
        if task.status=='scenario_completed':
            api.stage='debrief';task.run_debrief({'test':api},None,None,provider.MODEL)
        save(target/'scenarios'/f'{case["id"]}.json',task.to_dict())
        rows.append({'id':case['id'],'status':task.status,'error':task.error})
        save(target/'progress.json',{'finished':len(rows),'expected':10,'rows':rows})
        phase('eq_collection',finished=len(rows),expected=10)
    phase('eq_judging',collected=len(rows))
    # Judge only complete cases; retain errors/unscored coverage explicitly.
    subprocess.run([sys.executable,str(ROOT/'grade_qwen_eq.py'),'--run',str(target),'--allow-incomplete'],check=True)


def run_retail():
    from loguru import logger
    logger.remove();logger.add(sys.stderr,level='ERROR')
    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner.batch import run_single_task
    from tau2.runner.helpers import select_run_tasks
    from tau2.runner.presets import load_cell_language
    from tau2.utils import llm_utils
    import tau2.evaluator.evaluator_nl_assertions as nl
    import run_qwen_retail as retail
    target=RUN/'retail10';(target/'tasks').mkdir(parents=True);(target/'calls').mkdir()
    baseline=json.loads((ROOT/'runs/qwen-retail10/protocol.json').read_text())
    config_data=copy.deepcopy(baseline['config']);config_data['llm_agent']=provider.MODEL
    config=TextRunConfig.model_validate(config_data)
    loaded=load_cell_language('en','retail','text');tasks=select_run_tasks(config,loaded)
    assert [t.id for t in tasks]==json.loads((ROOT/'fixtures/retail10.json').read_text())['selected_task_ids']
    save(target/'protocol.json',{'config':config.model_dump(mode='json'),
        'matched_qwen_protocol':True,'backend':RUNTIME_VERSION,
        'kv_cache':'F16','non_thinking':True,'tool_call_format':'xml'})
    adapter=provider.retail_provider(target);llm_utils._generate_once=adapter.call
    nl.DEFAULT_LLM_NL_ASSERTIONS=retail.JUDGE
    nl.DEFAULT_LLM_NL_ASSERTIONS_ARGS={'reasoning_effort':'xhigh'}
    rows=[]
    for task in tasks:
        adapter.task_id=task.id;save(target/'tasks'/f'{task.id}.input.json',task.model_dump(mode='json'))
        try:
            result=run_single_task(config,task,seed=300,save_dir=None,auto_review=False)
        except CandidateFailure as exc:
            save(target/'tasks'/f'{task.id}.failure.json',{'task_id':task.id,
                'status':'candidate_budget_or_format_failure','reward':0.0,'candidate_budget_failure':True,
                'trajectory_complete':False,'upstream_outcome_evaluation_completed':False,'reason':str(exc)})
            rows.append({'id':task.id,'reward':0.0,'termination':'candidate_budget_or_format_failure'})
        else:
            save(target/'tasks'/f'{task.id}.json',result.model_dump(mode='json'))
            rows.append({'id':task.id,'reward':result.reward_info.reward,'termination':result.termination_reason.value})
        save(target/'progress.json',{'finished':len(rows),'expected':10,'rows':rows})
        phase('retail',finished=len(rows),expected=10,passed=sum(x['reward']==1 for x in rows))


def main():
    if RUN.exists():raise RuntimeError('Existing outcome directory; refusing overwrite/retry')
    RUN.mkdir(parents=True)
    manifest=json.loads((WORK/'weights-verification.json').read_text())
    assert manifest['verified'] and args.weights.stat().st_size==manifest['bytes']
    with args.weights.open('rb') as stream: actual=hashlib.file_digest(stream,'sha256').hexdigest()
    assert actual==manifest['sha256']
    save(RUN/'weights-verification.json',{**manifest,'actual_sha256':actual})
    hashes={}
    for name in ['eq10.json','retail10.json']:
        data=(ROOT/'fixtures'/name).read_bytes()
        hashes[name]=hashlib.sha256(data).hexdigest()
    fixture=json.loads((ROOT/'fixtures/retail10.json').read_text())
    for relative,expected in fixture['source_sha256'].items():
        assert hashlib.sha256((ROOT/'vendor/tau2-bench'/relative).read_bytes()).hexdigest()==expected
    # No production voice service is running; do not start, freeze, or replace it.
    baseline=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True).strip()
    assert int(baseline)<128,'Unrelated GPU residency changed; inspect before running'
    with socket.socket() as sock:
        assert sock.connect_ex(('127.0.0.1',8083))!=0,'Port already owned'
    save(RUN/'protocol.json',{
        'candidate':'Nanbeige4.3-3B Q8_0','weights_precision':'Q8_0','context':32768,
        'kv_cache':'F16 K/V','non_thinking':True,'fixture_sha256':hashes,
        'eq_output_cap':12000,'eq_deadline_seconds':600,
        'retail_output_cap':1024,'retail_deadline_seconds':180,
        'retail_task_seconds':1800,'retail_max_steps':200,'candidate_seed':42,
        'eq_dialogue_temperature':0.7,'eq_dialogue_min_p':0.1,
        'eq_debrief_temperature':0.5,'eq_debrief_min_p':0.0,
        'retail_temperature':0.5,'retail_min_p':0.1,
        'top_p':0.95,'top_k':20,'repeat_penalty':1.0,'presence_penalty':0,
        'judge':'Codex CLI gpt-6.1-sol / xhigh','runtime':RUNTIME_VERSION,
        'sampling':'Unchanged per-stage baseline settings; not publisher maximum-thinking recipe',
        'differences_from_bf16':['Q8_0 weights rather than BF16; same F16 KV cache, runtime, context and sampling',
            'Interactive generated histories and customer branches can diverge; speed observations are not fixed-input performance measurements'],
        'differences_from_33b':['Q8_0 weights versus IQ2_M',
            'Nanbeige architecture with looped layers; model-specific tokenizer/template',
            'Newer llama.cpp for nanbeige architecture support',
            'F16 K/V rather than Q4_0 K/V',
            'No STT/embeddings resident in current host snapshot; historical peak is not directly comparable',
            'CLI version and evaluation date differ; judge model and effort unchanged'],
        'gpu_baseline_mib':int(baseline),'resource_sample_seconds':2,
        'official_leaderboard_score':False,'voice_latency_measured':False})
    server=None;stop=threading.Event()
    thread=threading.Thread(target=monitor,args=(stop,),daemon=True)
    def interrupted(signum,frame):raise InterruptedError(f'Signal {signum}')
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
    try:
        thread.start();phase('loading_cuda')
        command=[str(args.runtime/'llama-server'),'--model',str(args.weights),
            '--alias',provider.MODEL,'--host','127.0.0.1','--port','8083',
            '--n-gpu-layers','99','--ctx-size','32768','--parallel','1','--fit','off',
            '--cache-type-k','f16','--cache-type-v','f16','--flash-attn','on',
            '--batch-size','128','--ubatch-size','128','--threads','6','--jinja',
            '--verbosity','4','--reasoning','off','--no-reasoning-preserve',
            '--reasoning-format','deepseek','--no-context-shift',
            '--chat-template-kwargs','{"enable_thinking":false,"preserve_thinking":false,"tool_call_format":"xml"}']
        save(RUN/'server-command.json',{'argv':command})
        with (RUN/'server.log').open('w') as log:
            server=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,env=ENV,start_new_session=True)
        save(RUN/'owned-server.json',{'pid':server.pid})
        for _ in range(240):
            if server.poll() is not None:raise RuntimeError('Server exited during preflight; see retained server.log')
            try:
                if requests.get(provider.BASE+'/health',timeout=2).status_code==200:break
            except requests.RequestException:pass
            time.sleep(1)
        else:raise TimeoutError('Server load deadline')
        log=(RUN/'server.log').read_text()
        matches=re.findall(r'offloaded (\d+)/(\d+) layers',log)
        assert matches and matches[-1][0]==matches[-1][1],'Full GPU placement not confirmed'
        save(RUN/'server-props.json',requests.get(provider.BASE+'/props',timeout=10).json())
        result=provider.generate([{'role':'user','content':'Reply with READY only.'}],[],RUN/'smoke-text',cap=32,temperature=0.5,deadline=180)
        assert result['content'].strip() and not result['tool_calls']
        tools=[{'type':'function','function':{'name':'echo','description':'Return the integer value.',
            'parameters':{'type':'object','properties':{'value':{'type':'integer'}},'required':['value']}}}]
        tool=provider.generate([{'role':'user','content':'Call echo with value 7. Do not answer in text.'}],tools,RUN/'smoke-tool',cap=128,temperature=0.5,deadline=180)
        assert tool['tool_calls'] and tool['tool_calls'][0]['function']['name']=='echo'
        assert json.loads(tool['tool_calls'][0]['function']['arguments'])=={'value':7}
        # Exercise the actual EQ debrief adapter before scored collection.
        api=provider.EQAPI(RUN/'smoke-eq-debrief');api.case='preflight';api.stage='debrief'
        answer=api.generate(provider.MODEL,[{'role':'user','content':'Reply with READY only.'}],temperature=0.5,max_tokens=12000,min_p=None)
        assert answer.strip()
        phase('smoke_passed',non_thinking=True,full_gpu=True)
        run_eq();phase('retail',finished=0,expected=10);run_retail();phase('completed')
    except BaseException as exc:
        save(RUN/'error.json',{'error':f'{type(exc).__name__}: {exc}','at':ownership.now()})
        phase('error',error=type(exc).__name__)
        raise
    finally:
        if server and server.poll() is None:
            server.terminate()
            try:server.wait(timeout=30)
            except subprocess.TimeoutExpired:server.kill();server.wait()
        stop.set()
        if thread.is_alive():thread.join(timeout=5)
        save(RUN/'cleanup.json',{'checked_at':ownership.now(),
            'owned_server_stopped':server is None or server.poll() is not None,
            'gpu':subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free','--format=csv,noheader,nounits'],text=True).strip(),
            'production_services_modified':False})

if __name__=='__main__':main()
