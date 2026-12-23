import os,json,re,datetime,ipaddress,getpass
from pathlib import Path
import http.client,oci
TOKEN=Path('pushplus_token')
def push(message,key=None):
    try:
        if key is None:
            if not TOKEN.exists():return False
            key=TOKEN.read_text().strip()
        conn=http.client.HTTPSConnection('www.pushplus.plus',timeout=10)
        try:
            body=json.dumps(dict(token=key,title='凤凰城 · ARM 抢机',content=message,template='txt',channel='wechat'))
            conn.request('POST','/send',body,{'Content-Type':'application/json'})
            r=conn.getresponse()
            if r.status==200 and json.loads(r.read(65536)).get('code')==200:return True
        finally:
            conn.close()
        print('微信推送未受理，请检查 PushPlus 配置')
    except Exception:
        print('微信推送失败，请检查网络或令牌')
    return False

def login_info(client,cfg,x,d):
    try:
        vn=oci.core.VirtualNetworkClient(cfg,timeout=(5,10),retry_strategy=oci.retry.NoneRetryStrategy())
        for a in client.list_vnic_attachments(cfg['tenancy'],instance_id=x.id).data:
            if a.lifecycle_state!='ATTACHED':continue
            nic=vn.get_vnic(a.vnic_id).data
            if not nic.is_primary or not nic.public_ip:continue
            ip=str(ipaddress.IPv4Address(nic.public_ip))
            cmd=f'ssh -i "$HOME/.oci/arm-retry/login" ubuntu@{ip}'
            Path('result.tmp').write_text(f'凤凰城 · {x.availability_domain}\n{ip}\n{cmd}\n')
            Path('result.tmp').replace('RESULT.txt')
            d['ip']=ip
            return True
    except Exception as e:
        print('读取公网 IP 暂未成功',type(e).__name__)
    return False

if __name__=='__main__':
    os.umask(0o077)
    print('配置后，PushPlus 将收到任务状态和每日统计。公网 IP、SSH 命令和私钥不会发送。')
    key=getpass.getpass('粘贴 PushPlus 个人令牌并回车，将发送测试通知（输入不回显，留空取消） ').strip()
    if not key:raise SystemExit
    if not re.fullmatch('[a-zA-Z0-9_-]{10,128}',key):raise SystemExit('令牌格式有误')
    if push('微信通知测试，配置已连接。',key):
        Path('token.tmp').write_text(key)
        Path('token.tmp').replace(TOKEN)
        print('测试消息已受理，已保存。请在微信核对是否收到。')
