import importlib.util, os, sqlite3, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
def load(name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
fleet=load('fleet-capacity');mail=load('engine-email-alerts')

class PreparationTests(unittest.TestCase):
    def test_fleet_rounding_and_no_certification(self):
        for count,nodes in [(10,1),(25,3),(50,5),(100,10),(500,50)]:
            p=fleet.plan(count)
            self.assertEqual(p['active_nodes'],nodes)
            self.assertFalse(p['assumptions']['real_broker_capacity_certified'])
            self.assertGreaterEqual(nodes*10,count)
            self.assertLessEqual(2+10,16*.75)

    def test_email_private_secret_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'secret';path.write_text('test-only-password');path.chmod(0o600)
            env=dict(EA_ALERT_SMTP_HOST='smtp.gmail.com',EA_ALERT_SMTP_USER='sender@example.com',
                EA_ALERT_SMTP_PASSWORD_FILE=str(path),EA_ALERT_EMAIL_TO='eacloudhoster@gmail.com')
            self.assertEqual(mail.configuration(env)['EA_ALERT_EMAIL_TO'],'eacloudhoster@gmail.com')
            path.chmod(0o644)
            with self.assertRaises(ValueError):mail.configuration(env)
            path.chmod(0o600);env['EA_ALERT_EMAIL_TO']='a@example.com\nBcc: stolen@example.com'
            with self.assertRaises(ValueError):mail.configuration(env)

    def test_durable_retry_and_no_duplicate_after_confirmation(self):
        db=sqlite3.connect(':memory:')
        mail.queue_alert(db,dict(alerts=['disk capacity'],observed_at=1))
        calls=[]
        def fail(*args):raise OSError('transport failure')
        self.assertEqual(mail.deliver(db,{},fail),0)
        self.assertEqual(db.execute('SELECT attempts,sent FROM outbox').fetchone(),(1,None))
        self.assertEqual(mail.deliver(db,{},lambda *a:calls.append(a)),0)
        db.execute('UPDATE outbox SET due=0');db.commit()
        self.assertEqual(mail.deliver(db,{},lambda *a:calls.append(a)),1)
        self.assertEqual(mail.deliver(db,{},lambda *a:calls.append(a)),0)
        self.assertEqual(len(calls),1)
        db.close()

if __name__=='__main__':unittest.main()
