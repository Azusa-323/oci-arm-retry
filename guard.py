import sys,json
def onerror(kind,err,tb):
 if isinstance(err,oci.exceptions.ServiceError) and err.status in (401,429,500,502,503,504) or isinstance(err,oci.exceptions.RequestException):
  print('临时查询错误',getattr(err,'status',kind.__name__),flush=True)
  os._exit(75)
 sys.__excepthook__(kind,err,tb)
import oci,os,concurrent.futures as cf
sys.excepthook=onerror
c=oci.config.from_file(os.path.expanduser('~/.oci/arm-retry/config'))
t=c['tenancy']
i=oci.identity.IdentityClient(c)
n=oci.core.VirtualNetworkClient(c)
b=oci.core.BlockstorageClient(c)
m=oci.core.ComputeClient(c)
def ls(f,*a,**kw):
 for z in range(5):
  try:return oci.pagination.list_call_get_all_results(f,*a,**kw).data
  except oci.exceptions.ServiceError as err:
   if err.status!=401 or z==4:raise
   import time;time.sleep(3)
ads=[a.name for a in ls(i.list_availability_domains,t)]
print(ads)
shape='VM.Standard.A1.Flex'
def check():
 cs=[t]+[x.id for x in ls(i.list_compartments,t,compartment_id_in_subtree=True) if x.lifecycle_state=='ACTIVE']
 with cf.ThreadPoolExecutor(6) as pool:
  jobs=[]
  for k in cs:
   jobs.extend([pool.submit(ls,m.list_instances,k),pool.submit(ls,b.list_volumes,compartment_id=k)])
   jobs.extend(pool.submit(ls,b.list_boot_volumes,availability_domain=a,compartment_id=k) for a in ads)
  active=[x for j in jobs for x in j.result() if x.lifecycle_state!='TERMINATED']
  print('compartments',len(cs),'resources',[(getattr(x,'shape',None),getattr(x,'size_in_gbs',None),x.lifecycle_state) for x in active])
  arms=[x for x in active if getattr(x,'shape','')==shape]
  if arms:
   if len(arms)!=1 or sum(getattr(x,'size_in_gbs',0) for x in active)>200:
    raise SystemExit('capacity guard')
   x=arms[0]
   print('FOUND '+json.dumps(dict(id=x.id,marker=(x.freeform_tags or {}).get('arm-job'))))
   sys.exit(10)
  if any(getattr(x,'shape','')==shape or x.display_name=='arm-ubuntu-1' for x in active) or sum(getattr(x,'size_in_gbs',0) for x in active)>150:raise SystemExit('capacity guard')
if __name__=='__main__':
 import sys,shlex
 if not any(r.is_home_region and r.region_name=='us-phoenix-1' for r in ls(i.list_region_subscriptions,t)):sys.exit('wrong region')
 check()
 if "--resize" in sys.argv: sys.exit(11)
 sub,=[s for s in ls(n.list_subnets,t) if s.display_name=='public subnet-vcn-arm-free' and not s.prohibit_public_ip_on_vnic and not s.availability_domain and s.lifecycle_state=='AVAILABLE']
 imgs=ls(m.list_images,t,shape=shape,operating_system='Canonical Ubuntu',lifecycle_state='AVAILABLE')
 img=next(x for x in sorted(imgs,key=lambda x:x.time_created,reverse=True) if '24.04' in x.display_name and 'aarch64' in x.display_name and not x.compartment_id)
 print(img.display_name)
 if '--inspect' in sys.argv:
  for sl in sub.security_list_ids:
   print([(r.source,r.protocol,str(r.tcp_options.destination_port_range) if r.tcp_options else '') for r in n.get_security_list(sl).data.ingress_security_rules])
 print('PLAN '+json.dumps(dict(ads=sorted(ads),sub=sub.id,img=img.id,tenant=t)))
