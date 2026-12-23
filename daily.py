import datetime as dt,html,re,json,collections
from pathlib import Path
import extras
folder=Path('reports')
def rows():
    data=[]
    for line in Path('provision.log').read_text(errors='replace').splitlines():
        m=re.search(r'^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d) +第 \d+ 次申请 (?:1C6G )?\S*?(AD-\d+)$',line)
        if m:data.append([*m.groups(),'待确认'])
        elif data and data[-1][-1]=='待确认':
            for pattern,result in [('out of (host )?capacity','库存不足'),('NotAuthenticated|401 ','鉴权失败'),('TooManyRequests|429 ','限流'),('已提交 1 核','已提交'),('网络异常|服务暂时异常|申请已停止','异常')]:
                if re.search(pattern,line,re.I):
                    data[-1][-1]=result
                    break
    return data

def render(d,send=False):
    folder.mkdir(exist_ok=True)
    now=dt.datetime.now()
    today=str(now.date())
    yesterday=str(now.date()-dt.timedelta(days=1))
    byday=collections.defaultdict(list)
    data=rows()
    for row in data:byday[row[0]].append(row)
    byday[today]
    dates=sorted(byday,reverse=True)
    css="""body{background:#f3f6f8;color:#162c42;font:16px -apple-system,sans-serif;max-width:880px;margin:4% auto;padding:0 20px}section{background:white;border-radius:16px;padding:20px;margin:16px 0}nav,a,small{color:#29677a}nav{display:flex;gap:14px;flex-wrap:wrap}h1{letter-spacing:-1px}b{font-size:26px}article{display:flex;justify-content:space-between;flex-wrap:wrap;gap:14px}figure{display:flex;align-items:end;height:155px;gap:1%;margin:24px 0}i{width:3.2%;background:#157f79;text-align:center;font:11px monospace;position:relative;border-radius:4px 4px 0 0}i span{position:absolute;bottom:100%;left:0;width:100%}i em{position:absolute;top:100%;left:0;width:100%;font-style:normal;color:#678}table{border-collapse:collapse;width:100%;text-align:left}td,th{padding:9px 0;border-bottom:1px solid #eee}summary{cursor:pointer}code{overflow-wrap:anywhere}"""
    for day in dates:
        target=folder/(day+'.html')
        if target.exists() and day not in (today,yesterday):continue
        entries=byday[day]
        hours=collections.Counter(int(a[1][:2]) for a in entries)
        ads=collections.Counter(a[2] for a in entries)
        outcomes=collections.Counter(a[3] for a in entries)
        bars=''.join(f'<i style="height:{hours[h]*92/max(1,max(hours.values(),default=0))}%"><span>{hours[h] or ""}</span><em>{h if h%3==0 else ""}</em></i>' for h in range(24))
        links=''.join(f'<a href="{x}.html">{x}</a>' for x in dates if x!=day)
        records=''.join(f'<tr><td>{t}</td><td>{a}</td><td>{o}</td></tr>' for _,t,a,o in reversed(entries))
        stats=''.join(f'<div><small>{a}</small><br><b>{v}</b></div>' for a,v in [('当日申请',len(entries)),('库存不足',outcomes['库存不足']),('已提交',outcomes['已提交']),('其他及待确认',len(entries)-outcomes['库存不足']-outcomes['已提交'])])
        adtext='　'.join(f'{a} · {ads[a]} 次' for a in ['AD-1','AD-2','AD-3'])
        status=''
        if day==today:
            status=f"<p>累计申请 {sum(d['counts'].values())} 次　扩容尝试 {d.get('resize_count',0)} 次</p><p>{html.escape(d['status'])}　·　更新于 {now:%H:%M:%S}</p>"
        body=f'''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>凤凰城 · {day}</title><style>{css}</style>
        <small>OCI　/　US WEST　·　PHOENIX　/　ARM A1</small><h1>{day} 抢机日报</h1>
        <nav><a href="index.html">最新</a>{links}</nav>{status}<section><article>{stats}</article><p>{adtext}</p></section>
        <section><strong>每小时申请次数</strong>　<small>按 Mac 本地时间</small><figure>{bars}</figure></section>
        <section><details open><summary>申请明细 · 最新在前</summary><table><tr><th>时间</th><th>可用域</th><th>结果</th></tr>{records}</table></details></section></html>'''
        target.write_text(body)
        if day==today:(folder/'index.html').write_text(body)
    sent=Path('report-sent')
    if send and now.hour>=8 and extras.TOKEN.exists() and yesterday in byday and (not sent.exists() or sent.read_text()!=yesterday):
        v=byday[yesterday]
        n=sum(x[-1]=='库存不足' for x in v)
        if extras.push(f'{yesterday} 共申请 {len(v)} 次，库存不足 {n} 次。当前状态为{d["status"]}。'):sent.write_text(yesterday)

def refresh(d):
    try:render(d,True)
    except Exception as e:print('日报生成失败',type(e).__name__)
def tick(d):
    now=dt.datetime.now()
    key=now.strftime('%F %H')
    if now.hour in (0,8) and getattr(tick,'last',None)!=key:
        tick.last=key
        refresh(d)
if __name__=='__main__':render(json.loads(Path('state.json').read_text()))
