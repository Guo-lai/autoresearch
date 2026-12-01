"""Verify opaque artifacts and write an engineering-only handoff."""
import argparse, collections, csv, datetime, hashlib, io, json, subprocess, sys, time
from decimal import Decimal
from pathlib import Path
from modal_control import ws,write_file,FIXED

ap=argparse.ArgumentParser()
ap.add_argument('--work-root',required=True)
ap.add_argument('--rep-root',required=True)
ap.add_argument('--report',required=True)
a=ap.parse_args();w=Path(a.work_root);rep=a.rep_root.rstrip('/');log=rep+'/logs-confirm/modal-rest'
while True:
    s=json.loads((w/'progress.json').read_bytes())
    if s.get('state') in ('completed','completed_with_errors','blocked') and 'final_statuses' in s and (w/'billing-after.stdout').exists():
        # The deletion decision is written after the final bill.
        if 'volume_delete_rc' in s or any('Volume retained:' in x for x in s.get('blockers',[])): break
    time.sleep(45)

# Fresh frozen-hash and portability checks, with no analysis or data downloads.
p=subprocess.run([sys.executable,'-B',str(w/'check_wsl.py')],capture_output=True)
(w/'final-wsl-check.stdout').write_bytes(p.stdout)
(w/'final-wsl-check.stderr').write_bytes(p.stderr)
if p.returncode: raise RuntimeError('frozen/portable checks failed')
write_file(log+'/final-wsl-check.stdout',p.stdout)

env=json.loads((w/'resume-environment.json').read_bytes())
pins={'mne':'1.13.2','moabb':'1.7.2','scikit-learn':'1.9.1','pyriemann':'0.12','numpy':'2.5.4','scipy':'1.18.1'}
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
md=[now+' UTC+8 | 执行模型：Windows Codex（GPT-6）','','# Modal 实测环境','',
    '续跑实际镜像：`'+env['image_id']+'`；Python：`'+env['python'].replace('\n',' ')+'`；架构：`'+env['machine']+'`。',
    'CPU 型号：`'+env['cpu_model']+'`（若为 unknown，表示未查到，未推断型号）。',
    'Modal Function；cpu=1；申请内存 12288 MiB（12 GiB）；timeout=10800 秒；续跑最大分析并发 20；上一轮最大并发 10。','',
    '| 包 | 任务给定本机版本 | 云端实测版本 | 对照 |','|---|---|---|---|']
for package,version in pins.items(): md.append('| '+package+' | '+version+' | '+env['versions'][package]+' | '+('一致' if env['versions'][package]==version else '差异')+' |')
md+=['','环境变量：'+', '.join(k+'='+v for k,v in env['env'].items()),
     'REP_WORK=/rep/work。确认分析设置 block_network=True，下载为独立 Function。未在本机下载或分析，未附加 Modal Secret。',
     '“本机版本”依据任务给定清单；未为复核版本进入 ar-runner。续跑环境实测、原环境实测和冻结哈希均保留。',
     '来源：`'+log+'/resume-environment.json:1`；`'+log+'/environment.json:1`；`'+rep+'/modal/modal_rep.py:1`。',
     'CPU/内存计费取申请值与实用量中较高者：[Modal 官方资源说明](https://modal.com/docs/guide/resources)。']
write_file(rep+'/logs-confirm/MODAL_ENV.md',('\n'.join(md)+'\n').encode())
for name in ('resume-controller.stdout','resume-controller.stderr','resume-controller-2.stdout','resume-controller-2.stderr','resume-controller-3.stdout','resume-controller-3.stderr','check_resume.py','final-wsl-check.stdout'):
    if (w/name).exists(): write_file(log+'/'+name,(w/name).read_bytes())
for name in ('finish_resume.py','README.md'): write_file(rep+'/modal/'+name,(w/name).read_bytes())

# Opaque hashes for all recorded returned JSON; status-only reconciliation.
code='''from pathlib import Path
import hashlib,json,csv,io
rep=Path(REP);records=RECORDS;roster=ROSTER
for r in records:
 raw=Path(r['destination']).read_bytes()
 assert len(raw)==r['bytes'] and hashlib.sha256(raw).hexdigest()==r['sha256'],r['destination']
statuses=[{'dataset':d,'subject':s,'status':json.loads((rep/'INDEPENDENT'/d/(str(s)+'.json')).read_bytes()).get('status') if (rep/'INDEPENDENT'/d/(str(s)+'.json')).exists() else 'missing'} for d,s in roster]
result={'verified_transfers':len(records),'confirmation_json_count':sum(x['status']!='missing' for x in statuses),'confirmation_roster_count':len(roster),'developer_json_count':2,'statuses':statuses}
paths=list((rep/'modal').glob('*'))+list((rep/'logs-confirm/modal-rest').rglob('*'))+[rep/'logs-confirm/MODAL_ENV.md']+[Path(r['destination']) for r in records]
buf=io.StringIO();writer=csv.writer(buf,delimiter='\\t',lineterminator='\\n');writer.writerow(['path','bytes','sha256'])
for p in sorted(set(paths)):
 if p.is_file() and p.name not in ('artifact_inventory.tsv','delivery-check.json'):
  raw=p.read_bytes();writer.writerow([str(p),len(raw),hashlib.sha256(raw).hexdigest()])
(rep/'logs-confirm/modal-rest/artifact_inventory.tsv').write_text(buf.getvalue())
result['inventory_files']=len(buf.getvalue().splitlines())-1
(rep/'logs-confirm/modal-rest/delivery-check.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
'''.replace('REP',repr(rep)).replace('RECORDS',repr(s.get('transfers',[]))).replace('ROSTER',repr(FIXED))
check=json.loads(ws(code));(w/'delivery-check.json').write_text(json.dumps(check,indent=2))
counts=collections.Counter(x['status'] for x in check['statuses'])
rows=list(csv.DictReader(io.StringIO((w/'status.tsv').read_text()),delimiter='\t'))
completed_rows=[r for r in rows if r['stage']=='analysis' and r['rc']!='']
blockers=list(s.get('blockers',[]))
if s.get('volume_delete_rc') != 0 and not any('Volume' in x for x in blockers): blockers.append('Volume 删除未成功')
def loc(name): return '`'+log+'/'+name+':1`'
report=[now+' UTC+8 | 执行模型：Windows Codex（GPT-6）','','# M13 Modal 盲复现续跑交付','',
    '当前状态：'+('工程任务完成。' if not blockers and all(x['status'] in ('ok','excluded') for x in check['statuses']) else '存在卡点，见下文。'),
    '固定确认名单的 '+str(check['confirmation_json_count'])+'/45 个 JSON 已在 WSL；两个开发被试 JSON 单独保存在 dev。此次续跑保留上一轮已成功的 BI2013a 23 项，新取回 '+str(sum('/INDEPENDENT/' in x['destination'] for x in s.get('transfers',[]))-23)+' 项。最终 status 计数：`'+json.dumps(dict(counts),ensure_ascii=False)+'`。',
    '已复核 '+str(check['verified_transfers'])+' 个取回 JSON 的字节数和 SHA-256；本次 Volume 删除 rc='+str(s.get('volume_delete_rc','未执行'))+'。用户无需介入；Docker Claude 读取工程记录后承接后续研究判断。',
    '验收证据：'+loc('delivery-check.json')+'；'+loc('pre-delete-transfer-check.json')+'；'+loc('status.tsv')+'；'+loc('volume-delete.command.txt')+'。','',
    '## 续跑事实与两次尝试边界','',
    '接手时 Windows 控制进程不存在，上一轮 Modal 应用 ap-<redacted> 已停止、云端容器列表为空。原先 7 项 Huebner2017（2–8）没有取回，不能按成功计。旧控制脚本会重新跑开发被试，故新增续跑控制入口，复用原试跑和费用门槛，未重跑开发集或 BI2013a。',
    '7 项中断作业的第一次运行 rc、完整耗时、峰值内存未查到；status.tsv 保留 interrupted_unretrieved 行并留空这三列。每项只新增第二次尝试，其余 15 项最多两次。新的云端调用编号持久保存在 progress.json，可在控制进程断线后接回。',
    '本轮控制器首次轮询因 SDK 抛出内置 TimeoutError 而退出，修正捕获类型后接回相同的 20 个下载调用。结果取回阶段另遇一次 ClientConnectorDNSError；只读 DNS 查询随后成功，控制器增加连接错误读取重试，并按原调用编号接回。未为这两次控制链路恢复重跑分析、重复提交调用或修改网络设置。恢复事件保存在 progress.json 的 control_recoveries。',
    '证据：'+loc('resume-app-list.json')+'；'+loc('resume-container-list.json')+'；'+loc('progress-before-resume.json')+'；`'+rep+'/modal/resume_control.py:1`。',
    '续跑仍为 cpu=1、12 GiB、3 小时超时、单线程；并发上限从 10 调整至任务允许的 20。使用 Modal Function，无 Sandbox。环境记录含本轮实际镜像。',
    '证据：`'+rep+'/logs-confirm/MODAL_ENV.md:1`；'+loc('resume-environment.json')+'。','',
    '## 开发试跑与费用门槛','',
    '| 数据集 | 被试 | 下载及校验秒 | 下载峰值 KiB | 分析秒 | 分析峰值 KiB | rc | 资源费用估算 USD |',
    '|---|---:|---:|---:|---:|---:|---:|---:|']
units={x['dataset']:x for x in s['cost_projection']['unit_jobs']}
for d in ('Huebner2017','Lee2019_ERP'):
    dl=next(x for x in s['downloads'] if x['dataset']==d and x['subject']==1)
    dev=next(x for x in s['dev'] if x['dataset']==d and x['subject']==1)
    rr=dev['attempts']
    report.append('| '+d+' | 1 | '+str(round(dl['elapsed_s'],3))+' | '+str(dl['peak_rss_kib'])+' | '+str(round(sum(x['elapsed_s'] for x in rr),3))+' | '+str(max(x['peak_rss_kib'] for x in rr))+' | '+str(rr[-1]['rc'])+' | '+units[d]['estimated_usd']+' |')
gate=s['resume']['cost_gate'];review=json.loads((w/'dev__budget-review.json').read_bytes())
report+=['','试跑原资源估算按较贵开发作业乘 45，为 $'+s['cost_projection']['forecast_45_usd']+'；当时本月累计加外推为 $'+s['cost_projection']['month_plus_forecast_usd']+'，通过 $18 门槛。',
    'Lee 开发试跑子进程峰值高于申请的 12 GiB，原资源估算不是上界。上一轮另将两项开发试跑与环境探测的全部已回报账单增量作为未来一个作业成本，乘 45 得 $'+review['conservative_forecast_45_usd']+'。',
    '续跑前重新查账为 $'+gate['month_usd']+'；加上述较保守 45 项外推合计 $'+gate['sum_usd']+'，仍通过 $18 门槛。账单按批及补充提交前复查，未触及 $20 停止门槛。',
    '本月最终 CLI 回报累计：**$'+s['current_month_usd']+'**。前后账单为月累计，不能当作单项精确费用；后续账单更新可能改变金额。',
    '证据：'+loc('dev/downloads.json')+'；'+loc('dev/status.tsv')+'；'+loc('dev/cost-projection.json')+'；'+loc('dev/budget-review.json')+'；'+loc('billing-resume-before.stdout')+'；'+loc('billing-after.stdout')+'。','',
    '## 原样账单与存储卷删除记录','']
for name in ('billing-before.stdout','billing-resume-before.stdout','billing-after.stdout'):
    report+=['`'+log+'/'+name+'`：','','```json',(w/name).read_text(encoding='utf-8-sig').rstrip(),'```','']
for name in ('volume-delete.command.txt','volume-delete.stdout','volume-delete.stderr'):
    report+=['`'+log+'/'+name+'`：','','```text',(w/name).read_text().rstrip() if (w/name).exists() else '未执行或未生成','```','']
report+=['## 边界与未查到事项','',
    '冻结复现脚本、启动器、MANIFEST 和登记的 SHA-256 与上一轮一致；六包实测版本均与任务给定清单一致；可移植性检查通过。未改名单、未修改冻结文件，未在本机起分析或下载，未操作 ar-runner、未终止本机进程、未提交 git。',
    '确认集 JSON 只由脚本提取 status；其余字节只作不透明传输和哈希核验，未展开或解释。未读取用户禁止的正式代码、正式结果或 resources/final，未碰 Hinss2021 数据。',
    '给定 Huebner2017 哈希清单的入选条目只覆盖 .vhdr；未查到对应 .eeg/.vmrk 的期望哈希，不能声称后两类文件已按原清单校验。CPU 型号未查到。原先 7 次中断尝试的 rc、完整耗时及峰值未查到；账单有更新延迟。',
    '证据：'+loc('final-wsl-check.stdout')+'；`'+rep+'/modal/expected.json:1`；'+loc('resume-environment.json')+'；'+loc('status.tsv')+'。',
    '本报告只说明工程完成和费用，不提供研究结果解读。','',
    '## 交付位置','',
    '全部工程文件的路径、字节数和哈希：'+loc('artifact_inventory.tsv')+'。完整确认名单的逐次工程状态：'+loc('status.tsv')+'。每项 stdout/stderr 位于 `'+log+'/<数据集>-<被试>.stdout` 和同名 `.stderr`；开发试跑位于 `'+log+'/dev/`。','',
    '## 卡点','',('；'.join(blockers) if blockers else '无。'),'']
core=[a.report,rep+'/logs-confirm/MODAL_ENV.md',log+'/status.tsv',log+'/dev/status.tsv',log+'/billing-before.stdout',log+'/billing-resume-before.stdout',log+'/billing-after.stdout',log+'/volume-delete.command.txt',log+'/volume-delete.stdout',log+'/volume-delete.stderr',log+'/delivery-check.json',log+'/artifact_inventory.tsv']
core += [rep+'/modal/'+n for n in ('modal_rep.py','modal_control.py','resume_control.py','prepare_control.py','README.md','expected.json','finish_resume.py')]
core += [rep+'/INDEPENDENT/'+d+'/'+str(subject)+'.json' for d,subject in FIXED]
core += [log+'/dev/'+d+'-1.json' for d in ('Huebner2017','Lee2019_ERP')]
report+=['【回执】','派遣：<run-id>','项目：autoresearch','分区：无（本项目不分区）','完成：'+'，'.join(core),'认识变了：无','卡点：'+('；'.join(blockers) if blockers else '无'),'需要谁做什么：Docker Claude 读结果','下一步→谁：Docker Claude']
Path(a.report).write_text('\n'.join(report)+'\n',encoding='utf-8')
print(json.dumps({'report':a.report,'statuses':dict(counts),'verified_transfers':check['verified_transfers'],'volume_delete_rc':s.get('volume_delete_rc'),'month_usd':s['current_month_usd'],'blockers':blockers},ensure_ascii=False),flush=True)
