import contextlib, io, json, tempfile, unittest
from pathlib import Path
from controller import Controller,sha,atomic,ROOT,GOLD,CAND,ESPBACK
class Fake:
    def __init__(self):
        self.id='stock-boot';self.rel='stock';self.e={'saved_entry':'stock-entry'};self.fail=None
        self.enabled=False;self.expired=False;self.reboots=0
    def bootid(self):return self.id
    def release(self):return self.rel
    def env(self):return dict(self.e)
    def select(self,e):self.e['next_entry']=e
    def clear(self):self.e.pop('next_entry',None)
    def check_mounts(self,m):pass
    def system(self,m):pass
    def enable(self):self.enabled=True
    def expiry(self):self.expired=True
    def labels(self,*p):pass
    def reboot(self):self.reboots+=1
    def point(self,n):
        if self.fail==n:raise RuntimeError('injected '+n)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name);self.c=self.base/'control';self.c.mkdir();self.o=Fake()
        for p in ['boot/efi/m1n1','boot/loader/entries','boot/grub2','usr/lib/modules/experimental']:
            (self.base/p).mkdir(parents=True)
        for n,b in [(GOLD,b'good'),(CAND,b'candidate'),('vmlinuz',b'kernel'),('initramfs.img',b'initrd'),('entry.conf',b'entry')]:
            (self.c/n).write_bytes(b)
        m={'stock_release':'stock','release':'experimental','stock_entry':'stock-entry','entry':'one-shot','stock_files':{},'hashes':{x.name:sha(x) for x in self.c.iterdir()}}
        for n,b in [('boot/efi/m1n1/boot.bin',b'good'),('boot/vmlinuz-experimental',b'kernel'),('boot/initramfs-experimental.img',b'initrd'),('boot/grub2/grub.cfg',b'original grub')]:
            (self.base/n).write_bytes(b)
        m['stock_files']['/boot/grub2/grub.cfg']=sha(self.base/'boot/grub2/grub.cfg')
        (self.c/'manifest.json').write_text(json.dumps(m))
        self.x=Controller(self.base,self.c,self.o)
    def tearDown(self):self.tmp.cleanup()
    def assert_stock(self):
        self.assertEqual(self.x.boot.read_bytes(),b'good')
        self.assertEqual(self.o.e['saved_entry'],'stock-entry')
        self.assertNotIn('next_entry',self.o.e)
        self.assertFalse(self.x.entry.exists())
    def test_normal(self):
        self.x.arm();self.assertEqual(self.x.boot.read_bytes(),b'candidate')
        self.assertTrue(self.o.enabled and self.o.expired)
        self.assertEqual(self.x.espbackup.read_bytes(),b'good')
        self.assertEqual(self.o.e['next_entry'],'one-shot')
        self.x.early();self.assertEqual(self.x.boot.read_bytes(),b'candidate')
        self.o.id='new';self.o.rel='experimental';self.o.clear()
        self.x.early();self.assert_stock()
        self.x.return_stock();self.assertEqual(self.o.reboots,1)
        self.o.id='third';self.o.rel='stock';self.x.early();self.assert_stock();self.assertFalse(self.x.state.exists())
    def test_expire(self):
        self.x.arm();self.x.expire();self.assert_stock();self.assertFalse(self.x.state.exists());self.assertEqual(self.o.reboots,0)
    def test_fallback_stock(self):
        self.x.arm();self.o.id='new';self.x.early();self.assert_stock();self.assertFalse(self.x.state.exists())
    def test_other_oneshot(self):
        self.o.e['next_entry']='unrelated'
        with self.assertRaises(RuntimeError):self.x.arm()
        self.assertEqual(self.x.boot.read_bytes(),b'good');self.assertFalse(self.x.state.exists())
    def test_wrong_default(self):
        self.o.e['saved_entry']='wrong'
        with self.assertRaises(RuntimeError):self.x.arm()
        self.assertEqual(self.x.boot.read_bytes(),b'good')
    def test_bad_artifact(self):
        (self.c/CAND).write_bytes(b'corrupt')
        with self.assertRaises(RuntimeError):self.x.arm()
        self.assert_stock()
    def test_bad_backup(self):
        self.x.espbackup.write_bytes(b'corrupt')
        with self.assertRaises(RuntimeError):self.x.arm()
        self.assert_stock()
    def test_unexpected_boot_refusal(self):
        self.x.arm();self.x.boot.write_bytes(b'unexpected');self.o.id='new'
        with self.assertRaises(RuntimeError):self.x.early()
        self.assertEqual(self.x.boot.read_bytes(),b'unexpected')
    def test_wrong_entry_refusal(self):
        self.x.arm();self.x.entry.write_bytes(b'unexpected');self.o.id='new'
        with self.assertRaises(RuntimeError):self.x.early()
        self.assertEqual(self.x.entry.read_bytes(),b'unexpected')
    def test_missing_boot_recovery(self):
        self.x.arm();self.x.boot.unlink();self.o.id='new';self.x.early();self.assert_stock()
def injected(name):
    def t(self):
        self.o.fail=name
        with self.assertRaises(RuntimeError):self.x.arm()
        self.assert_stock();self.assertFalse(self.x.state.exists())
    return t
for n in ['enabled','backup','entry','selection','boot']:
    setattr(Tests,'test_rollback_'+n,injected(n))
if __name__=='__main__':
    with contextlib.redirect_stdout(io.StringIO()):unittest.main(verbosity=2)
