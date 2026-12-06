"""Network-free installer tests using synthetic bytes; no actual third-party assets."""
import asyncio
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_relay import Response, Session

spec=importlib.util.spec_from_file_location('assets',Path(__file__).resolve().parents[1]/'custom_components/homestar_companion/assets.py')
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)

BODY=b'GIF89a synthetic test fixture'
HASH=hashlib.sha1(f'blob {len(BODY)}\0'.encode()+BODY).hexdigest()
ITEM=('server/images/icons/current-conditions/Test.gif','homestar-weather','Test.gif',HASH,())
async def executor(fn,*args):return await asyncio.to_thread(fn,*args)

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_opt_in_install_retry(self):
        with tempfile.TemporaryDirectory() as root,patch.object(a,'MANIFEST',[ITEM]):
            s=Session(Response(payload=BODY))
            self.assertEqual(a.status(root)['weather']['present'],0)
            with self.assertRaises(a.AssetError):await a.install(root,s,executor)
            self.assertEqual(s.calls,[])
            r=await a.install(root,s,executor,accepted=True)
            self.assertEqual(r['installed'],['Test.gif']);self.assertEqual(r['groups']['weather']['present'],1)
            self.assertEqual(s.calls[0][0],a.SOURCE+ITEM[0]);self.assertFalse(s.calls[0][1]['allow_redirects'])
            dest=Path(root)/'www/homestar-weather/Test.gif';self.assertEqual(dest.read_bytes(),BODY)
            dest.write_bytes(b'existing user file')
            r=await a.install(root,s,executor,accepted=True)
            self.assertEqual(r['skipped'],['Test.gif']);self.assertEqual(len(s.calls),1);self.assertEqual(dest.read_bytes(),b'existing user file')
    async def test_bad_bytes_and_redirect(self):
        for res in [Response(302),Response(payload=b'GIF89a wrong checksum'),Response(payload=b'not a gif'),Response(payload=b'x'*(a.MAX_BYTES+1))]:
            with tempfile.TemporaryDirectory() as root,patch.object(a,'MANIFEST',[ITEM]):
                r=await a.install(root,Session(res),executor,accepted=True)
                self.assertEqual(r['failed'],['Test.gif']);self.assertFalse((Path(root)/'www').exists())
    async def test_symlink_and_alias(self):
        with tempfile.TemporaryDirectory() as root,tempfile.TemporaryDirectory() as outside,patch.object(a,'MANIFEST',[ITEM]):
            (Path(root)/'www').symlink_to(outside,target_is_directory=True)
            s=Session(Response(payload=BODY));r=await a.install(root,s,executor,accepted=True)
            self.assertEqual(r['failed'],['Test.gif']);self.assertEqual(s.calls,[]);self.assertFalse(list(Path(outside).iterdir()))
        with tempfile.TemporaryDirectory() as root,patch.object(a,'MANIFEST',[('server/fonts/Test.woff','homestar-fonts','Test.woff','unused',('Test.ttf',))]):
            p=Path(root)/'www/homestar-fonts';p.mkdir(parents=True);(p/'Test.ttf').write_bytes(b'user installed')
            s=Session();r=await a.install(root,s,executor,accepted=True)
            self.assertEqual(r['skipped'],['Test.woff']);self.assertEqual(s.calls,[]);self.assertEqual(r['groups']['fonts']['present'],1)

if __name__=='__main__':unittest.main()
