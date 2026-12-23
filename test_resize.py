import json, os, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch, Mock
import runner as r

class ResizeTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        for obj,name,value in [(r.oci.config,'from_file',dict(tenancy='t',region='us-phoenix-1')),
                               (r.extras,'login_info',True),(r,'notify',None)]:
            ctx=patch.object(obj,name,return_value=value)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.client=Mock()
        ctx=patch.object(r.oci.core,'ComputeClient',return_value=self.client)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.vm=NS(id='id',compartment_id='t',shape='VM.Standard.A1.Flex',
                   lifecycle_state='RUNNING',freeform_tags={'arm-job':'job'},
                   shape_config=NS(ocpus=1,memory_in_gbs=6))
        self.client.get_instance.return_value=NS(data=self.vm,headers={'etag':'tag'})
        self.d=dict(instance='id',marker='job',resize_count=0,phase='resize')
        self.update=self.client.update_instance

    def config(self,paid=False,targets=((2,12),(4,24))):
        Path('resize.json').write_text(json.dumps(dict(stages=targets,allow_paid_resize=paid)))

    def apply(self,cpu,ram):
        r.resize(self.d)
        self.assertEqual(self.update.call_args.args[0],'id')
        self.assertEqual(self.update.call_args.kwargs,dict(if_match='tag'))
        shape=self.update.call_args.args[1].shape_config
        self.assertEqual((shape.ocpus,shape.memory_in_gbs),(cpu,ram))
        self.vm.shape_config=shape

    def test_two_stages(self):
        self.config(True)
        self.apply(2,12)
        self.vm.lifecycle_state='MOVING'
        r.resize(self.d)
        self.assertEqual(self.update.call_count,1)
        self.vm.lifecycle_state='RUNNING'
        self.update.side_effect=r.oci.exceptions.ServiceError(500,'InternalError',{},'Out of host capacity.')
        r.resize(self.d)
        self.assertIn('库存不足',self.d['status'])
        self.update.side_effect=None
        self.apply(4,24)
        r.resize(self.d)
        self.assertEqual(self.d['phase'],'complete')
        self.assertEqual(self.update.call_count,3)
        self.client.launch_instance.assert_not_called()

    def test_disable_before_second_stage(self):
        self.config(True)
        self.apply(2,12)
        self.config(False)
        r.resize(self.d)
        self.assertTrue(self.d['done'])
        self.assertEqual(self.update.call_count,1)

    def test_bad_config(self):
        self.config('false')
        r.step(self.d)
        self.update.assert_not_called()
        self.config(True,[(4,24),(2,12)])
        with self.assertRaises(ValueError): r.stages()

    def test_custom_and_identity(self):
        self.config(True,[(2,12),(3,18)])
        self.apply(2,12)
        self.apply(3,18)
        self.vm.freeform_tags={}
        r.resize(self.d)
        self.assertIn('身份',self.d['status'])
        self.assertEqual(self.update.call_count,2)

if __name__=='__main__':
    unittest.main()
