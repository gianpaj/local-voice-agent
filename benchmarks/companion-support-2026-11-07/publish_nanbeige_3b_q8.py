#!/usr/bin/env python3
"""Audit and export retained Nanbeige3B Q8_0 evidence. Never performs inference.

Usage: python publish_nanbeige_3b_q8.py --run-root /path/to/dated-run
The dated root contains run/, weights-verification.json and judge-preflight/.
Requires jsonschema (the prepared benchmark environment provides it).
"""
import argparse, csv, hashlib, json, math, re, shutil, socket, statistics
from pathlib import Path
import jsonschema

BENCH=Path(__file__).resolve().parent
P=argparse.ArgumentParser();P.add_argument('--run-root',type=Path,required=True)

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if src.suffix=='.csv':dst.write_text(src.read_text())  # LF-only public export; raw source unchanged.
    else:shutil.copyfile(src,dst)
def csvsave(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
def distribution(values):
    values=sorted(v for v in values if v is not None)
    def percentile(q):
        at=(len(values)-1)*q;lo=math.floor(at);hi=math.ceil(at)
        return values[lo]+(values[hi]-values[lo])*(at-lo)
    return {'n':len(values),'mean':statistics.mean(values),'p50':percentile(.5),'p95':percentile(.95),'min':min(values),'max':max(values)} if values else {'n':0}

def main():
    work=P.parse_args().run_root.resolve();run=work/'run'
    dest=BENCH/'results/nanbeige-3b-q8-2026-12-10'
    protocol=read(run/'protocol.json')
    assert read(run/'progress.json')['phase']=='completed'
    assert not (run/'error.json').exists()
    assert not list(run.rglob('*.failure.json'))
    assert protocol['context']==32768 and protocol['non_thinking']
    for name,h in protocol['fixture_sha256'].items():assert sha(BENCH/'fixtures'/name)==h
    weights=read(run/'weights-verification.json')
    assert weights['verified'] and weights['actual_sha256']==weights['sha256']
    assert weights['filename']=='Nanbeige4.3-3B-Q8_0.gguf'
    server=(run/'server.log').read_text()
    for evidence in ['general.architecture str              = nanbeige','type q8_0:  156 tensors','offloaded 45/45 layers','5632.00 MiB']:
        assert evidence in server,evidence
    # These are observed runtime buffers, not total driver allocation.
    buffer_lines=[s.split(' I ',1)[-1] for s in server.splitlines() if ('buffer size =' in s or 'offloaded 45/45' in s or 'type q8_0:' in s or 'model params ' in s)]
    model=protocol['candidate'];alias='nanbeige-4.3-3b-q8_0'
    calls=[];groups={};source_hashes={}
    for suite,cap in [('eq10',12000),('retail10',1024)]:
        rows=[]
        for path in sorted((run/suite/'calls').glob('*/timing.json')):
            folder=path.parent;timing=read(path);request=read(folder/'request.json')
            assert request['model']==alias and request['max_tokens']==cap
            assert request['chat_template_kwargs']=={'enable_thinking':False,'preserve_thinking':False,'tool_call_format':'xml'}
            for k,v in [('top_p',.95),('top_k',20),('presence_penalty',0),('repeat_penalty',1.),('seed',42)]:assert request[k]==v
            debrief=suite=='eq10' and folder.name.endswith('-debrief')
            assert request['temperature']==(.5 if suite=='retail10' or debrief else .7)
            assert request['min_p']==(0. if debrief else .1)
            pre=read(folder/'preflight.json')
            assert pre['prompt_tokens']+pre['output_cap']+pre['margin']<=32768
            assert not timing['error'] and not timing['reasoning_output_present']
            assert timing['finish_reason'] in ('stop','tool_calls')
            assert timing['usage']['completion_tokens']<cap
            events=[json.loads(line) for line in (folder/'response.jsonl').read_text().splitlines()]
            assert all(not e.get('error') and e['model']==alias for e in events)
            assert events[-1]['usage']==timing['usage']
            assert not any(c.get('delta',{}).get('reasoning_content') for e in events for c in e.get('choices',[]))
            counts=timing['timings'];usage=timing['usage']
            assert counts['cache_n']+counts['prompt_n']==usage['prompt_tokens']
            assert counts['predicted_n']==usage['completion_tokens']
            row={'suite':suite,'call_id':folder.name,'stage':'debrief' if debrief else ('dialogue' if suite=='eq10' else 'retail'),
                'first_content_seconds':timing['first_content_seconds'],'wall_seconds':timing['wall_seconds'],
                'decode_tokens_per_second':counts['predicted_per_second'],
                'prompt_ms':counts['prompt_ms'],'prompt_fresh_tokens':counts['prompt_n'],
                'prompt_cached_tokens':counts['cache_n'],'prompt_total_tokens':usage['prompt_tokens'],
                'output_tokens':usage['completion_tokens'],'decode_ms':counts['predicted_ms'],
                'finish_reason':timing['finish_reason'],'reasoning_output_present':False,
                'output_cap':cap,'temperature':request['temperature'],'min_p':request['min_p'],
                'request_sha256':sha(folder/'request.json'),'timing_sha256':sha(path),
                'raw_stream_sha256':sha(folder/'response.jsonl')}
            rows.append(row);calls.append(row)
        if suite=='eq10':assert len(rows)==38 and sum(r['stage']=='debrief' for r in rows)==10
        else:assert len(rows)==110
        groups[suite]={k:distribution([r[k] for r in rows]) for k in ['first_content_seconds','wall_seconds','decode_tokens_per_second']}
        groups[suite]['prompt_processing_seconds']=distribution([r['prompt_ms']/1000 for r in rows])
        groups[suite]['candidate_attempts']=sum(read(p).get('model')==alias for p in (run/suite/'calls').glob('*/request.json'))
        groups[suite]['tool_only_calls']=sum(r['first_content_seconds'] is None for r in rows)
        assert groups[suite]['candidate_attempts']==len(rows)
        csvsave(dest/suite/'candidate-call-audit.csv',rows)
    # Audit every CLI-backed rubric/customer/semantic call, including raw no-tool events.
    judges=[]
    for result in sorted(run.rglob('result.json')):
        folder=result.parent;meta=read(result)
        assert meta['status']=='completed' and meta['exit_code']==0
        assert meta['model_requested']=='gpt-6.1-sol' and meta['reasoning_effort']=='xhigh'
        assert not meta['forbidden_tool_events'] and not meta['tools_allowed']
        assert meta['fresh_ephemeral_session'] and not meta['separate_api_requests']
        assert sha(folder/'prompt.txt')==meta['prompt_sha256']
        schema=read(folder/'schema.json')
        assert hashlib.sha256(json.dumps(schema,sort_keys=True).encode()).hexdigest()==meta['schema_sha256']
        jsonschema.validate(read(folder/'answer.json'),schema)
        events=[json.loads(s) for s in (folder/'events.jsonl').read_text().splitlines() if s.strip()]
        forbidden={'command_execution','mcp_tool_call','web_search','file_change','tool_call'}
        assert not any(e.get('item',{}).get('type') in forbidden for e in events)
        assert any(e.get('type')=='turn.completed' for e in events)
        judges.append({'call_id':str(folder.relative_to(run)),**meta})
    assert len([j for j in judges if j['call_id'].startswith('eq10/')])==10
    ids=read(BENCH/'fixtures/eq10.json')['selected_ids']
    eq=read(run/'eq10/codex-judge/summary.json')
    criteria=['demonstrated_empathy','pragmatic_ei','depth_of_insight','social_dexterity','emotional_reasoning','message_tailoring']
    scores=[]
    for sid in ids:
        scenario=run/'eq10/scenarios'/f'{sid}.json';record=read(scenario)
        assert record['status']=='completed' and record['debrief_response'] and not record['error']
        judge=run/'eq10/codex-judge/scenarios'/sid
        assert sha(scenario)==read(judge/'source.json')['sha256']
        answer=read(judge/'answer.json');scores.append(statistics.mean(answer[k] for k in criteria))
    assert math.isclose(statistics.mean(scores),eq['quality_score']) and eq['judged_scenarios']==10
    retail_ids=read(BENCH/'fixtures/retail10.json')['selected_task_ids'];outcomes=[]
    for sid in retail_ids:
        path=run/'retail10/tasks'/f'{sid}.json';data=read(path)
        assert data['task_id']==sid
        reward=data['reward_info'];assert reward['db_check']['db_match']==(sid!='14')
        outcomes.append({'id':sid,'reward':reward['reward'],'db_match':reward['db_check']['db_match'],
            'nl_assertions':reward.get('nl_assertions',[]),'communicate_checks':reward.get('communicate_checks',[]),
            'reward_basis':reward.get('reward_basis'),'termination':data['termination_reason'],
            'trajectory_sha256':sha(path),'input_sha256':sha(run/'retail10/tasks'/f'{sid}.input.json'),
            'action_checks_matched':sum(c['action_match'] for c in reward['action_checks']),
            'action_checks_total':len(reward['action_checks'])})
    assert len(outcomes)==10 and sum(o['reward']==1 for o in outcomes)==8
    # Equivalent non-candidate controls are structurally identical to the frozen baseline.
    current=read(run/'retail10/protocol.json')['config']
    baseline=read(BENCH/'results/nanbeige-iq2m/retail10/protocol.json')['config']
    differences=[k for k in current.keys()|baseline.keys() if current.get(k)!=baseline.get(k)]
    assert differences==['llm_agent']
    bf16=BENCH/'results/nanbeige-3b-bf16-2026-12-09'
    bf_protocol=read(bf16/'protocol.json')
    controls=['context','kv_cache','non_thinking','fixture_sha256','eq_output_cap','eq_deadline_seconds',
        'retail_output_cap','retail_deadline_seconds','retail_task_seconds','retail_max_steps',
        'candidate_seed','eq_dialogue_temperature','eq_dialogue_min_p','eq_debrief_temperature',
        'eq_debrief_min_p','retail_temperature','retail_min_p','top_p','top_k','repeat_penalty',
        'presence_penalty','judge','runtime','gpu_baseline_mib']
    assert all(protocol[k]==bf_protocol[k] for k in controls)
    assert all((o['id']=='19')==any(not a['met'] for a in o['nl_assertions']) for o in outcomes)
    bf_local=work.parent/'2026-12-09-nanbeige-3b-bf16/run'
    for sid in ids:
        left=read(sorted((bf_local/'eq10/calls').glob(f'*-{sid}-dialogue/request.json'))[0])
        right=read(sorted((run/'eq10/calls').glob(f'*-{sid}-dialogue/request.json'))[0])
        left.pop('model');right.pop('model');assert left==right
    left=read(bf_local/'server-command.json')['argv'];right=read(run/'server-command.json')['argv']
    for flag in ['--model','--alias']:left[left.index(flag)+1]=right[right.index(flag)+1]='CANDIDATE'
    assert left==right
    resources=list(csv.DictReader((run/'resources.csv').open()))
    peak=max(resources,key=lambda r:int(r['gpu_used_mib']))
    cleanup=read(run/'cleanup.json');assert cleanup['owned_server_stopped'] and not cleanup['production_services_modified']
    with socket.socket() as sock:assert sock.connect_ex(('127.0.0.1',8083))!=0
    summary={'candidate':model,'phase':'completed','date':'2026-12-10','eq_score':eq['quality_score'],
        'eq_scored':len(scores),'eq_expected':10,'retail_passed':sum(o['reward']==1 for o in outcomes),
        'retail_finished':10,'retail_expected':10,'candidate_calls':len(calls),
        'candidate_budget_or_format_failures':0,'judge_calls':len(judges),
        'judge_model':'gpt-6.1-sol','judge_effort':'xhigh','performance':groups,
        'peak_gpu_mib':int(peak['gpu_used_mib']),'peak_gpu_gib':int(peak['gpu_used_mib'])/1024,
        'peak_gpu_sample':peak,'resource_samples':len(resources),
        'minimum_host_available_gib':min(int(r['host_available_kib']) for r in resources)/1024**2,
        'gpu_baseline_mib':protocol['gpu_baseline_mib'],'resource_sample_seconds':2,
        'runtime_observations':buffer_lines,'historical_gpu_residency_matched':False,'bf16_controls_matched':controls,
        'retail_config_differences_from_33b':differences,'official_leaderboard_score':False,
        'voice_latency_measured':False,'cleanup_verified':True}
    for name in ['protocol.json','progress.json','weights-verification.json','resources.csv','cleanup.json']:
        copy(run/name,dest/name)
    props=read(run/'server-props.json')
    save(dest/'server-observations.json',{'runtime':protocol['runtime'],'buffer_lines':buffer_lines,
        'model_alias':props.get('model_alias'),'default_generation_settings':props.get('default_generation_settings')})
    save(dest/'summary.json',summary);save(dest/'retail10/outcomes.json',outcomes)
    save(dest/'codex-provenance.json',judges)
    csvsave(dest/'candidate-call-metrics.csv',calls)
    for folder in ['eq10/scenarios','retail10/tasks']:
        for source in sorted((run/folder).glob('*.json')):copy(source,dest/folder/source.name)
    for suite,names in [('eq10',['progress.json']),('retail10',['progress.json','protocol.json']),
        ('eq10/codex-judge',['protocol.json','summary.json','scores.csv','progress.json'])]:
        for name in names:copy(run/suite/name,dest/suite/name)
    for judge in (run/'eq10/codex-judge/scenarios').iterdir():
        for name in ['prompt.txt','schema.json','answer.json','request.json','result.json','source.json']:
            copy(judge/name,dest/'eq10/codex-judge/scenarios'/judge.name/name)
    # Preserve the script/transport bytes used, separately from any future shared edits.
    implementations={'run_nanbeige_3b_q8.py':BENCH/'run_nanbeige_3b_q8.py'}
    old=work.parent/'2026-11-07-voice-agent-evaluations'
    for name in ['run_qwen_eq.py','nanbeige_provider.py','run_qwen_retail.py','codex_cli_judge.py','grade_qwen_eq.py','candidate_failure.py']:
        if (old/name).exists():implementations[name]=old/name
    save(dest/'implementation-hashes.json',{name:sha(path) for name,path in implementations.items()})
    save(dest/'audit.json',{'status':'passed','fixture_hashes':protocol['fixture_sha256'],
        'checks':['Q8_0 identity/checksum metadata and observed runtime placement',
        '38 EQ and 101 retail local candidate streams; caps, sampling and non-thinking checked',
        'Every independent CLI judgment/customer call schema, prompt hash and raw no-tool event audit',
        'All ten EQ source hashes and rubric aggregation independently recomputed',
        'All ten retail outcomes, retained failures and fixed non-candidate controls',
        'BF16 deployment controls and all ten first EQ request payloads match except weights/alias',
        'Raw resource maximum recomputed; owned server stopped and port closed'],
        'candidate_calls':len(calls),'judge_calls':len(judges),'retail_outcomes':outcomes,
        'resources_export':{'raw_sha256':sha(run/'resources.csv'),'published_sha256':sha(dest/'resources.csv'),
            'transformation':'CRLF to LF only; original resource log unchanged'}})
    # Hash every exported evidence file; raw streams/CLI logs stay local.
    save(dest/'evidence-sha256.json',{str(p.relative_to(dest)):sha(p) for p in sorted(dest.rglob('*')) if p.is_file() and p.name not in ['evidence-sha256.json','RESULTS.md']})
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
