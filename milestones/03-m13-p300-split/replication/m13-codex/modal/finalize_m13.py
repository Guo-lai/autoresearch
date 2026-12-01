"""Engineering handoff supporting explicit missing outputs; no score parsing."""
import argparse,collections,csv,datetime,hashlib,io,json,subprocess,sys
from pathlib import Path
from modal_control import FIXED,statuses,write_file,ws,total_cost

ap=argparse.ArgumentParser();ap.add_argument('--work-root',required=True);ap.add_argument('--rep-root',required=True);ap.add_argument('--report',required=True);a=ap.parse_args()
w=Path(a.work_root);rep=a.rep_root.rstrip('/');log=rep+'/logs-confirm/modal-rest'
s=json.loads((w/'progress.json').read_bytes());now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
def read_output(name):
 raw=(w/name.replace('/','__')).read_bytes()
 return raw.decode('utf-16') if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else raw.decode('utf-8-sig')
def store(name,raw):
 if isinstance(raw,str):raw=raw.encode()
 (w/name.replace('/','__')).write_bytes(raw);write_file(log+'/'+name,raw)
def loc(name,needle=None):
 p=w/name.replace('/','__');line=1
 if p.exists() and needle:
  line=next((i for i,v in enumerate(read_output(name).splitlines(),1) if needle in v),1)
 return '`'+log+'/'+name+':'+str(line)+'`'
for name in ('modal_rep.py','modal_control.py','resume_control.py','recovery_control.py','rescue_watchers.py','finalize_m13.py','orchestrate_finish.py'):
 if (w/name).exists():write_file(rep+'/modal/'+name,(w/name).read_bytes())
for pattern in ('*controller*.stdout','*controller*.stderr','rescue-watchers*.stdout','rescue-watchers*.stderr','*trace*.txt','*transport-check.json','call-state-check.json','orchestration-*.txt'):
 for p in w.glob(pattern):store(p.name,p.read_bytes())
check=subprocess.run([sys.executable,'-B',str(w/'check_wsl.py')],capture_output=True)
store('final-wsl-check.stdout',check.stdout);store('final-wsl-check.stderr',check.stderr)
if check.returncode:raise RuntimeError('frozen hash or portability check failed')
checks=[json.loads(line) for line in check.stdout.decode().splitlines() if line.startswith('{')]
assert any(x.get('frozen_assets_unchanged') is True for x in checks)
assert any(x.get('portability_rc')==0 for x in checks),'portable checker reported a failure'
env=json.loads((w/'recovery-environment.json').read_bytes())
pins={'mne':'1.13.2','moabb':'1.7.2','scikit-learn':'1.9.1','pyriemann':'0.12','numpy':'2.5.4','scipy':'1.18.1'}
assert env['machine']=='x86_64' and env['versions']==pins
md=[now+' UTC+8 | 执行模型：Windows Codex（GPT-6）','','# Modal 实测环境','',
 '实际恢复镜像：`'+env['image_id']+'`；Python：`'+env['python'].replace('\n',' ')+'`；架构：`'+env['machine']+'`。',
 'CPU 型号：未查到（容器 /proc/cpuinfo 未提供 model name）。cpu=1；申请 12288 MiB；timeout=10800 秒；分析并发上限 20。原批次并发 10。','',
 '| 包 | 任务给定本机版本 | 云端实测 | 对照 |','|---|---|---|---|']
md+=['| '+k+' | '+v+' | '+env['versions'][k]+' | 一致 |' for k,v in pins.items()]
md+=['','环境变量：'+', '.join(k+'='+v for k,v in env['env'].items()),
 '初始启动层额外设置 block_network=True，导致云端大返回包上传失败；恢复镜像取消此额外限制。冻结 rep_audit.py 和 portable_launch.py 完全未改，分析子进程仍由冻结脚本自带的禁网约束；下载始终独立在前。',
 '恢复版先将结果包持久写入本次 Volume，再返回。未向云端附加 Modal Secret，未上传本机数据或凭据。',
 '来源：`'+log+'/environment.json:1`、`'+log+'/resume-environment.json:1`、`'+log+'/recovery-environment.json:1`、`'+rep+'/modal/modal_rep.py:1`。',
 '“本机版本”来自任务给定清单，未进入 ar-runner 导入包。']
write_file(rep+'/logs-confirm/MODAL_ENV.md',('\n'.join(md)+'\n').encode())
readme='''# M13 Modal continuation

Use recovery_control.py with explicit --work-root and --rep-root after checking
for an existing live controller. Do not start a second live controller.
The work root must contain progress.json, status.tsv, payload and control code.
FunctionCall IDs are persisted; reconnect them instead of repeating analysis.

rep_audit.py, portable_launch.py, MANIFEST and registration remain byte-frozen.
The child command includes --null and still enforces its own network prohibition.
Do not add block_network=True to the wrapper: Modal's large result upload requires
the storage service. Recovery bundles are written to the task Volume before return.

Remote TimeoutError may be a terminal serialized cloud exception. Check call graph
status before treating it as get(timeout=0) pending. Failed original containers may
no longer contain recoverable artifacts. Never assume an unobserved original
internal retry count leaves another analysis attempt. Exceeding the fixed attempt
budget requires a new explicit decision; missing outputs are an acceptable report.

Rescued JSON remains sealed. Only status is parsed; exact command rc/time/peak may
be unavailable and must remain blank. inotify observer resource fields are not used.
All numeric research interpretation is reserved for the project reviewer.

finalize_m13.py writes environment, raw billing evidence, artifact inventory and
the requested receipt report. The output and temporary roots are parameters.
'''
write_file(rep+'/modal/README.md',readme.encode())
final=statuses(rep);s['final_statuses']=final
transfers=s.get('transfers',[])
code='''import csv,hashlib,io,json
from pathlib import Path
rep=Path(ROOT);records=RECORDS
for r in records:
 raw=Path(r['destination']).read_bytes();assert len(raw)==r['bytes'] and hashlib.sha256(raw).hexdigest()==r['sha256'],r['destination']
paths=list((rep/'modal').glob('*'))+list((rep/'logs-confirm/modal-rest').rglob('*'))+[rep/'logs-confirm/MODAL_ENV.md']+[Path(r['destination']) for r in records]
buf=io.StringIO();wr=csv.writer(buf,delimiter='\\t',lineterminator='\\n');wr.writerow(['path','bytes','sha256'])
for p in sorted(set(paths)):
 if p.is_file() and p.name not in ('artifact_inventory.tsv','delivery-check.json'):
  raw=p.read_bytes();wr.writerow([str(p),len(raw),hashlib.sha256(raw).hexdigest()])
(rep/'logs-confirm/modal-rest/artifact_inventory.tsv').write_text(buf.getvalue())
print(json.dumps({'verified_transfers':len(records),'confirmation_count':sum('/INDEPENDENT/' in r['destination'] for r in records),'developer_count':sum('/dev/' in r['destination'] for r in records),'inventory_files':len(buf.getvalue().splitlines())-1}))
'''.replace('ROOT',repr(rep)).replace('RECORDS',repr(transfers))
delivery=json.loads(ws(code));store('delivery-check.json',json.dumps(delivery,indent=2))
rows=list(csv.DictReader(io.StringIO((w/'status.tsv').read_text()),delimiter='\t'))
assert {(r['dataset'],int(r['subject'])) for r in rows}==set(FIXED)
counts=collections.Counter(x['status'] for x in final)
missing=[x for x in final if x['status'] not in ('ok','excluded')]
rescued=[r for r in rows if r['stage']=='analysis_rc_unavailable']
blockers=list(dict.fromkeys(s['blockers']))
if missing and not blockers:blockers=['missing output: '+x['dataset']+'-'+str(x['subject']) for x in missing]
vol=subprocess.run([sys.executable,'-B','-m','modal','volume','list','--json'],capture_output=True)
store('volume-list-after-delete.json',vol.stdout)
volume_absent=None
if vol.returncode==0:
 vv=json.loads(vol.stdout)
 if isinstance(vv,list) and all('name' in v for v in vv):volume_absent=all(v['name']!='m1x-<run-id>' for v in vv)
acceptance={'confirmation_retrieved':delivery['confirmation_count'],'developer_retrieved':delivery['developer_count'],'opaque_transfers_verified':delivery['verified_transfers'],'roster_size':45,'status_counts':dict(counts),'missing':missing,'rescued_rows_with_command_resources_unavailable':len(rescued),'volume_delete_rc':s.get('volume_delete_rc'),'volume_absent':volume_absent,'frozen_hash_and_portability_rc':check.returncode,'month_usd':s['current_month_usd'],'blockers':blockers}
store('acceptance.json',json.dumps(acceptance,indent=2))
delivery=json.loads(ws(code))
store('delivery-check.json',json.dumps(delivery,indent=2))
text=[now+' UTC+8 | 执行模型：Windows Codex（GPT-6）','','# M13 Modal 确认集续跑工程结果','',
 '**当前状态：'+('全部工程交付完成。' if not missing and not blockers else '部分完成，存在明确缺口。')+'** 固定确认名单取回 '+str(delivery['confirmation_count'])+'/45 个 JSON，开发试跑 2/2 个 JSON 单独存放。上一轮 BI2013a 的 23 项全部保留。',
 '结果仅作不透明传输、哈希核验和 status 提取，没有展开研究数值。本文不能替代复现一致性的科研判断。',
 '可用成果已取回并核验；未取回部分、资源统计缺失和尝试次数边界列在下方，交 Docker Claude 处理。',
 '验收证据：'+loc('acceptance.json','confirmation_retrieved')+'；'+loc('delivery-check.json','verified_transfers')+'；'+loc('status.tsv')+'。','',
 '## 哪些完成、哪些没有完成','',
 '最终 status 计数：`'+json.dumps(dict(counts),ensure_ascii=False)+'`。已复核 '+str(delivery['verified_transfers'])+' 个取回 JSON 的字节数和 SHA-256，其中确认集 '+str(delivery['confirmation_count'])+' 个、开发集 '+str(delivery['developer_count'])+' 个。',
 '尚未获得有效输出：'+('；'.join(x['dataset']+'-'+str(x['subject'])+'（'+str(x['status'])+'）' for x in missing) or '无')+'。',
 '启动层沿用的额外 block_network=True 在分析结束后拦住 Modal 的大结果包上传；云端堆栈位于 _upload_to_s3_url。初始 BI 和开发试跑的小包未暴露这个问题。已结束的原容器不可再读文件。恢复层取消这项额外限制，并在返回前持久保存结果；冻结分析脚本自身禁网没有改动。',
 '仍存活容器内的封存 JSON/日志先抢存到本次 Volume，再通过正常 Function 取回，没有为抢存重跑分析。'+str(len(rescued))+' 项抢存输出的原命令 rc、准确耗时、峰值内存未查到，工程表留空；观察器资源字段未用于分析资源统计。抢存日志不保证包含最后退出行，不能宣称这部分资源验收完整。表中 attempt 为该云端调用的起始编号，内部是否发生重试未查到。',
 '列出的 Huebner2017 缺口已占用两次调度尝试，未追加第三次。其余原调用的内部重试次数若未能取回，也不推定存在剩余次数。Huebner2017-12 的云端执行许可标记已撤下以阻止新的分析，数据文件未改，其抢存输出已保留。Huebner2017-11 已追加编号为 2 的尝试，但其原调用内部是否发生重试未查到，因此不能完整核证该项实际总尝试次数。现有调度记录也不足以逐次证明所有云端进程的实际启动次数。',
 '证据：'+loc('fetch-error-trace.txt','_upload_to_s3_url')+'；'+loc('closed-container.stderr')+'；'+loc('call-state-check.json')+'；'+loc('progress.json','exhausted')+'；'+loc('attempt-hold.command.txt')+'；'+loc('status.tsv')+'。','',
 '## 两项开发试跑与费用门槛','',
 '| 数据集 | 被试 | 下载及校验秒 | 下载峰值 KiB | 分析秒 | 分析峰值 KiB | rc | 资源费用估算 USD |','|---|---:|---:|---:|---:|---:|---:|---:|']
units={x['dataset']:x for x in s['cost_projection']['unit_jobs']}
for d in ('Huebner2017','Lee2019_ERP'):
 dl=next(x for x in s['downloads'] if x['dataset']==d and x['subject']==1);dev=next(x for x in s['dev'] if x['dataset']==d and x['subject']==1);rr=dev['attempts']
 text.append('| '+d+' | 1 | '+str(round(dl['elapsed_s'],3))+' | '+str(dl['peak_rss_kib'])+' | '+str(round(sum(x['elapsed_s'] for x in rr),3))+' | '+str(max(x['peak_rss_kib'] for x in rr))+' | '+str(rr[-1]['rc'])+' | '+units[d]['estimated_usd']+' |')
projection=s['cost_projection'];review=json.loads((w/'dev__budget-review.json').read_bytes());gate=s['recovery']['cost_gate']
text+=['','两项开发试跑没有重做。原 45 项资源费用外推 $'+projection['forecast_45_usd']+'；当时本月累计加外推 $'+projection['month_plus_forecast_usd']+'，通过 $18 门槛。',
 '因 Lee 开发试跑峰值超过申请内存，另以两项试跑和环境探测的全部账单增量作为单作业成本，乘 45 得到较保守外推 $'+review['conservative_forecast_45_usd']+'。恢复阶段重查账单 $'+gate['month_usd']+'，加该外推共 $'+gate['sum_usd']+'，仍通过 $18 门槛。',
 '**本月最终 CLI 回报累计：$'+s['current_month_usd']+'。** 这是月累计，不是单作业精确费用；账单更新延迟和实际资源使用可能改变最终金额。未达到 $20 提交停止线。',
 '证据：'+loc('dev/downloads.json')+'；'+loc('dev/status.tsv')+'；'+loc('dev/cost-projection.json','forecast_45_usd')+'；'+loc('dev/budget-review.json','conservative_forecast_45_usd')+'；'+loc('billing-recovery-before.stdout','cost')+'；'+loc('billing-after.stdout','cost')+'。','',
 '## 环境、边界与资源释放','',
 '环境：`'+rep+'/logs-confirm/MODAL_ENV.md:1`。Python 3.12、x86_64、六包版本与任务清单一致；CPU 型号未查到。cpu=1、12 GiB、单线程、单作业 3 小时上限。',
 '冻结复现脚本、启动器、MANIFEST、登记的四份哈希未变；可移植性检查通过。未修改名单、未提交 git，未在本机下载或分析，未动 ar-runner，未终止任何本机进程。',
 '未读取被禁止的正式代码或正式结果、未碰 Hinss2021 数据、未上传本机数据或凭据。只上传所需冻结小文件和本次控制代码。',
 '给定 Huebner2017 清单只覆盖入选 .vhdr；相应 .eeg/.vmrk 的期望哈希未查到，不能声称已按原清单校验。',
 '本次 Volume 删除 rc='+str(s.get('volume_delete_rc','未执行'))+'；删除后列表中是否缺席：'+(str(volume_absent) if volume_absent is not None else '未查到')+'。删除前已核验所有实际取回的文件；缺口没有伪装成已取回。',
 '证据：'+loc('final-wsl-check.stdout')+'；`'+rep+'/modal/expected.json:1`；'+loc('pre-delete-transfer-check.json')+'；'+loc('volume-delete.command.txt')+'；'+loc('volume-list-after-delete.json')+'。','',
 '## 原样账单和删除记录','']
for name in ('billing-before.stdout','billing-recovery-before.stdout','billing-after.stdout','volume-delete.command.txt','volume-delete.stdout','volume-delete.stderr'):
 text+=['`'+log+'/'+name+'`：','','```text',read_output(name).rstrip() if (w/name).exists() else '未生成','```','']
text+=['## 卡点','']+[('- '+x) for x in blockers]
if not blockers:text+=['无。']
text+=['','继续缺口需要 Docker Claude 先核对尝试登记，并在固定尝试上限之外确需重跑时取得新的明确授权；本轮不追加。','',
 '工程文件路径、字节数、SHA-256 见 '+loc('artifact_inventory.tsv')+'（排除清单自身及 delivery-check.json）；逐次工程状态见 '+loc('status.tsv')+'。可用作业 stdout/stderr 位于同目录对应数据集和被试文件；不可恢复的日志未伪造。','']
core=[a.report,rep+'/logs-confirm/MODAL_ENV.md',log+'/status.tsv',log+'/dev/status.tsv',log+'/billing-before.stdout',log+'/billing-recovery-before.stdout',log+'/billing-after.stdout',log+'/volume-delete.command.txt',log+'/volume-delete.stdout',log+'/volume-delete.stderr',log+'/artifact_inventory.tsv',log+'/acceptance.json']
core += [rep+'/modal/'+n for n in ('modal_rep.py','modal_control.py','resume_control.py','recovery_control.py','rescue_watchers.py','finalize_m13.py','orchestrate_finish.py','prepare_control.py','expected.json','README.md')]
core += [x['destination'] for x in transfers]
text+=['【回执】','派遣：<run-id>','项目：autoresearch','分区：无（本项目不分区）','完成：'+'，'.join(dict.fromkeys(core)),'认识变了：无','卡点：'+('；'.join(blockers) if blockers else '无'),'需要谁做什么：Docker Claude 读结果','下一步→谁：Docker Claude']
report='\n'.join(text)+'\n'
assert not any(v in report for v in ('AUC','Δ','效应方向'))
Path(a.report).write_text(report,encoding='utf-8')
print(json.dumps(acceptance,ensure_ascii=False),flush=True)
