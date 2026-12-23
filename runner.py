import random,datetime,fcntl,json,os,re,subprocess,sys,time,uuid
from pathlib import Path
import oci,extras,daily
state=Path('state.json')
def log(*args):
    print(datetime.datetime.now().strftime('%F %T'),*args,flush=True)

def save(d):
    tmp=state.with_suffix('.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False))
    tmp.replace(state)

def load():
    if state.exists():
        return json.loads(state.read_text())
    old=Path('provision.log').read_text(errors='replace')
    ads=re.findall(r'次申请 (\S+)',old)
    last=re.findall(r'([\d-]+ [\d:]+)  Attempt .*retrying in (\d+)s',old)
    due=datetime.datetime.fromisoformat(last[-1][0]).timestamp()+int(last[-1][1]) if last else 0
    return dict(counts={a:ads.count(a) for a in set(ads)},last=ads[-1] if ads else None,
                capacity=old.lower().count('out of host capacity'),due=due,status='等待下一轮')

def notify(msg):
    extras.push(msg)
    try:
        subprocess.run(['/usr/bin/osascript','-e','display notification "'+msg+'" with title "甲骨文云 · 凤凰城" sound name "Glass"'],check=True,timeout=15)
    except Exception as err:
        log('通知发送失败',type(err).__name__)

def finish(d,msg,instance=None):
    d.update(status=msg,done=True,instance=instance,due=0)
    if instance: d.pop('pending',None)
    save(d)
    log(msg,instance or '')
    notify(msg)

def retry_interval():
    return random.randint(270,330)

def delay(d,msg,seconds=None):
    if seconds is None:
        seconds=retry_interval()
    d.update(status=msg,due=time.time()+seconds)
    save(d)
    log(msg,seconds,'秒后重试')

def launch(p):
    cfg=oci.config.from_file('config')
    if cfg['tenancy']!=p['tenant'] or cfg['region']!='us-phoenix-1':
        raise ValueError('账户或区域已改变')
    client=oci.core.ComputeClient(cfg,retry_strategy=oci.retry.NoneRetryStrategy(),timeout=(20,120))
    M=oci.core.models
    ad,sub,img=p['ad'],p['sub'],p['img']
    req=M.LaunchInstanceDetails(availability_domain=ad,compartment_id=cfg['tenancy'],display_name='arm-ubuntu-1',shape='VM.Standard.A1.Flex',shape_config=M.LaunchInstanceShapeConfigDetails(ocpus=1,memory_in_gbs=6),source_details=M.InstanceSourceViaImageDetails(image_id=img,boot_volume_size_in_gbs=50),create_vnic_details=M.CreateVnicDetails(subnet_id=sub,assign_public_ip=True),freeform_tags={'arm-job':p['marker']},metadata={'ssh_authorized_keys':p['key']})
    return client.launch_instance(req,opc_retry_token=p['token']).data.id

def attempt(d,plan):
    if 'pending' not in d:
        ads=plan['ads']
        if set(ads).issubset(d.get('tried',[])):d['tried']=[]
        last=d['last']
        ad=ads[(ads.index(last)+1)%len(ads)] if last in ads else ads[0]
        while ad in d.get('tried',[]):ad=ads[(ads.index(ad)+1)%len(ads)]
        d['pending']=dict(ad=ad,sub=plan['sub'],img=plan['img'],tenant=plan['tenant'],
                          key=Path('login.pub').read_text().strip(),marker=uuid.uuid4().hex,token=str(uuid.uuid4()),created=time.time())
    p=d['pending']
    if time.time()-p['created']>=23*3600:
        return finish(d,'上次申请结果未确认，已暂停，请检查控制台')
    ad=p['ad']
    d['counts'][ad]=d['counts'].get(ad,0)+1
    d.update(last=ad,status='申请中',due=time.time()+retry_interval())
    save(d)
    log('第',sum(d['counts'].values()),'次申请 1C6G',ad)
    try:
        instance=launch(p)
    except oci.exceptions.ServiceError as err:
        log(err.status,err.code,err.message)
        if 'out of host capacity' in err.message.lower() or 'out of capacity' in err.message.lower():
            d.pop('pending')
            d['capacity']+=1
            d['tried']=list(dict.fromkeys(d.get('tried',[])+[ad]))
            if set(plan['ads'])-set(d['tried']):
                return delay(d,'库存不足，本轮切换可用域',2)
            d['tried']=[]
            d['rounds']=d.get('rounds',0)+1
            rest=random.randint(900,2700) if random.random()<0.05 else 0
            return delay(d,'本轮库存不足'+('，随机长休' if rest else ''),random.randint(480,600)+rest)
        if err.status in (401,408,429) or err.status>=500:
            return delay(d,'服务暂时异常 '+str(err.status),900 if err.status==429 else None)
        return finish(d,'申请已停止，请查看日志')
    except (oci.exceptions.RequestException,OSError):
        return delay(d,'网络异常，保留原申请')
    track(d,instance,p['marker'])

def track(d,instance,marker):
    d.pop('pending',None)
    d.update(instance=instance,marker=marker,phase='resize',tracking_since=time.time(),resize_count=0)
    delay(d,'已提交 1 核 6 GB 创建请求，等待运行后扩容',60)
    notify('已申请 1 核 6 GB，扩容时会重启，请暂缓部署服务')

def resize(d):
    iid=d['instance']
    cfg=oci.config.from_file('config')
    if cfg['region']!='us-phoenix-1':
        return finish(d,'区域已改变，停止扩容',iid)
    client=oci.core.ComputeClient(cfg,retry_strategy=oci.retry.NoneRetryStrategy(),timeout=(20,120))
    try:
        response=client.get_instance(iid)
        x=response.data
        if (x.id!=iid or x.compartment_id!=cfg['tenancy'] or x.shape!='VM.Standard.A1.Flex'
            or not d.get('marker') or (x.freeform_tags or {}).get('arm-job')!=d['marker']):
            return finish(d,'实例身份不匹配，停止扩容',iid)
        if x.lifecycle_state in ('PROVISIONING','STARTING','MOVING','UPDATING','CREATING_IMAGE'):
            return delay(d,'等待实例就绪 '+x.lifecycle_state,90)
        if x.lifecycle_state!='RUNNING':
            return finish(d,'实例状态为 '+x.lifecycle_state+'，停止扩容',iid)
        size=(x.shape_config.ocpus,x.shape_config.memory_in_gbs)
        if not d.get('ip') or size==(2,12):
            ok=extras.login_info(client,cfg,x,d)
            if ok and not d.get('ready_sent'):
                d['ready_sent']=True
                save(d)
                notify('实例已运行，登录信息已保存到本机。扩容可能重启实例。')
        if size==(2,12):
            if not ok and d.get('ip_checks',0)<6:
                d['ip_checks']=d.get('ip_checks',0)+1
                return delay(d,'扩容完成，复查公网 IP',90)
            if not ok:
                return finish(d,'扩容完成，公网 IP 请到控制台确认',iid)
            d['phase']='complete'
            return finish(d,'已确认 2 核 12 GB 实例正在运行，任务完成',iid)
        if size!=(1,6):
            return finish(d,'实例规格已改变，停止扩容',iid)
        M=oci.core.models
        req=M.UpdateInstanceDetails(shape=x.shape,shape_config=M.UpdateInstanceShapeConfigDetails(ocpus=2,memory_in_gbs=12))
        d['resize_count']+=1
        d.update(status='扩容中',due=time.time()+300)
        save(d)
        log('第',d['resize_count'],'次原机扩容 1C6G → 2C12G')
        client.update_instance(iid,req,if_match=response.headers['etag'])
        return delay(d,'已提交扩容，等待确认运行状态',180)
    except oci.exceptions.ServiceError as err:
        log('扩容',err.status,err.code,err.message)
        if 'capacity' in (err.message or '').lower() and err.status>=500:
            return delay(d,'扩容库存不足，保留原实例')
        if err.status in (401,408,412,429) or err.status>=500 or err.code in ('IncorrectState','Conflict'):
            return delay(d,'扩容暂时不可用，先复查原实例',900 if err.status==429 else None)
        return finish(d,'扩容已暂停，请查看日志',iid)
    except (oci.exceptions.RequestException,OSError):
        return delay(d,'网络异常，稍后复查原实例')

def step(d):
    expanding=d.get('phase')=='resize'
    if expanding and not d.get('instance'):
        return finish(d,'缺少实例标识，已停止')

    try:
        r=subprocess.run([sys.executable,'guard.py']+(['--resize'] if expanding else []),capture_output=True,text=True,timeout=180)
    except subprocess.TimeoutExpired:
        return delay(d,'资源查询超时')
    if r.returncode==75:
        return delay(d,'暂时无法查询资源，已跳过申请')
    if r.returncode==10:
        found=json.loads(r.stdout.split('FOUND ')[-1])
        if expanding and found['id']==d['instance']:
            return resize(d)
        marker=d.get('pending',{}).get('marker')
        if not expanding and marker and found['marker']==marker:
            return track(d,found['id'],marker)
        return finish(d,'发现其他 ARM 实例，已停止操作',d.get('instance') or found['id'])
    if expanding:
        if r.returncode==11 and time.time()-d['tracking_since']<900:
            return delay(d,'等待新实例可见',60)
        log(r.stderr[-700:])
        return finish(d,'未能核实扩容条件，已停止',d['instance'])
    if r.returncode:
        log(r.stderr[-700:])
        return finish(d,'资源检查未通过，已停止，请查看日志')
    attempt(d,json.loads(r.stdout.split('PLAN ')[-1]))

def main():
    lock=open('worker.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    d=load()
    save(d)
    daily.refresh(d)
    log('策略：1C6G → 2C12G，累计申请',sum(d['counts'].values()),d['status'])
    while not d.get('done'):
        while time.time()<d['due']:
            daily.tick(d)
            time.sleep(min(15,max(0,d['due']-time.time())))
        try:
            step(d)
            daily.refresh(d)
        except Exception:
            import traceback
            traceback.print_exc()
            notify('任务异常停止，请查看日志')
            raise

if __name__=='__main__':
    main()
