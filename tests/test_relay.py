"""Network-free tests of the relay's actual code (HA lifecycle tested separately)."""
import asyncio
import importlib.util
import json
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('relay',Path(__file__).resolve().parents[1]/'custom_components/homestar_companion/relay.py')
relay=importlib.util.module_from_spec(spec);spec.loader.exec_module(relay)

class Response:
    def __init__(self,status=200,payload=b'{"events": []}'):
        self.status=status;self.payload=payload;self.content_length=len(payload);self.content=self
    async def __aenter__(self): return self
    async def __aexit__(self,*args): pass
    async def iter_chunked(self,size):
        await asyncio.sleep(.01)
        yield self.payload

class Session:
    def __init__(self,response=None):self.response=response or Response();self.calls=[]
    def get(self,url,**kwargs):self.calls.append((url,kwargs));return self.response

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_validate(self):
        for path in ['football/nfl/teams/1/schedule','basketball/wnba/teams/20/schedule?season=2026&seasontype=3','soccer/usa.1/teams?limit=1000','hockey/nhl/teams/ABC']:
            self.assertEqual(relay.validate_path(path),path)
        for path in ['https://localhost/', '//evil.com','football/nfl/teams/../schedule','football/nfl/teams/1/schedule?url=http://x','football/nfl/teams/1/schedule#x','football/nfl/teams/%2f','football/nfl/teams/1/schedule\n','football/nfl/teams/1/schedule?season=2026&seasontype=1',None]:
            with self.assertRaises(relay.RelayError):relay.validate_path(path)
    async def test_cache(self):
        s=Session();r=relay.ESPNRelay(s);path='football/nfl/teams/1/schedule'
        self.assertEqual(await asyncio.gather(*[r.get(path) for _ in range(8)]),[{'events':[]}]*8)
        await r.get(path);self.assertEqual(len(s.calls),1);self.assertFalse(s.calls[0][1]['allow_redirects']);self.assertEqual(s.calls[0][0],relay.BASE+path)
        # Expire relative to the monotonic clock; its epoch is arbitrary.
        r.cache[path]=(relay.time.monotonic()-relay.TTL-1,{});await r.get(path);self.assertEqual(len(s.calls),2)
        await r.close();self.assertFalse(r.cache)
        with self.assertRaises(relay.RelayError):await r.get(path)
    async def test_invalid_responses(self):
        for res in [Response(302),Response(500),Response(payload=b'not json'),Response(payload=b'[]'),Response(payload=b'x'*(relay.MAX_BYTES+1))]:
            r=relay.ESPNRelay(Session(res));path='football/nfl/teams/1/schedule'
            with self.assertRaises(relay.RelayError):await r.get(path)
            self.assertFalse(r.cache);await r.close()

if __name__=='__main__':unittest.main()
