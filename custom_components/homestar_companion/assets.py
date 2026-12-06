"""Explicit personal-use downloads; no third-party asset bytes bundled."""
from __future__ import annotations
import asyncio
import hashlib
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import quote
import aiohttp

SOURCE = 'https://raw.githubusercontent.com/netbymatt/ws4kp/e213d01b4623db43bf45dfc449a6d090a4c4604c/'
TERMS = 'https://twcclassics.com/downloads.html'
# Pinned upstream Git blob hashes. Keep asset bytes outside this project.
FONTS = [
 ('Star4000.woff', 'cb697b8a9ae2b9c8db3571befabd5115536b53ae', ('Star4000.ttf','star4000.ttf','star4000.woff')),
 ('Star4000 Large.woff', 'f75c292cdd38068961841c863e2f59ea2c8d104b', ('Star4000 Large.ttf','star4000-large.ttf','star4000-large.woff')),
 ('Star4000 Extended.woff', '58a8a39d773d9ff9c9a871d5f18d9f41f0f0cb46', ('Star4000 Extended.ttf',)),
]
WEATHER = {
 'Blowing-Snow':'695e645c329438b6c6a3e6cd44ad55bdb465f32c', 'Clear':'fc90f3c2e64df65de5bc1726f41443e4e9c5bb92', 'Cloudy':'4dcc9310c7cd8866390a6df2d09784f0f958673f', 'Fog':'4067679b3822e36d46cd4392d314938e699fc6fa', 'Freezing-Rain-Snow':'53037cdc19b17dc21fb910763b9b6e06c807db26', 'Freezing-Rain':'83cccaa66f22796cd6fee0f98fe3bd1f761d73eb', 'Heavy-Snow':'c50903e3b5ba48c8bd352dbad643b52ae0dc51f3', 'Light-Snow':'8b397d140d8bb69d2bfdf819c19c47cecf7700eb', 'Mostly-Clear':'ce6be75a46e837a3adb09f5aaaee2f81c7a14724', 'No-Data':'b0568225bef783b8127664d039198e87d77c9159', 'Partly-Cloudy':'c0c2c1ff82163d0a1e3432323fc776d8176314d3', 'Rain-Sleet':'f348dafbe59b3160a3ad22129966d307b6fd0f24', 'Rain-Snow':'01fb52f6882451dfe71eac8a5e6b9b09087dd33e', 'Rain':'dcd709951c32f943a0d288a2bb027ac1c19b274b', 'Scattered-Thunderstorms-Day':'ff093916e9e238fc6b7539fe0dad800218239f8c', 'Scattered-Thunderstorms-Night':'00a5ab85117d4ebf6dd1b0a15e3418fc430f35e5', 'Shower':'15ed5efc8a73e7a979aa575ef3eb7e4dfcb54a97', 'Sleet':'2a098bbb50d263d7e6832691d103dd22f90ac442', 'Smoke':'fa53e47457132d03da792436e1a0ccdfa5bca272', 'Snow-Sleet':'f480a012027c00b0de14085c0cb99a968dc1c2a3', 'Sunny':'17f326503cafb4ba0829f8021b3f830fe317ae28', 'Thunderstorm':'647fd22832c1169ccb8bfca1f4dca93095ccb31d', 'Windy':'544a00ba4429b52fbb3eb95436cc213366ee1b41',
}
MOON = {'First-Quarter':'e43c46660b63fbbd678b80a793a4f30b99e07d24','Full-Moon-Degraded':'109272f19fc07abaed069e66b7a455cfd7536332','Full-Moon':'c9e5813bcdd8875f1d1b1264c8387831e3b80e01','Last-Quarter':'dd04d66f475a1bf796d7d5b80928343415c24dbb','New-Moon':'4283dd971b9a42b1c208f9acdc0db947c69d15c1'}
MANIFEST = [(f'server/fonts/{name}', 'homestar-fonts', name, digest, aliases) for name,digest,aliases in FONTS] + [(f'server/images/icons/{folder}/{name}.gif','homestar-weather',f'{name}.gif',digest,()) for folder,items in [('current-conditions',WEATHER),('moon-phases',MOON)] for name,digest in items.items()]
MAX_BYTES = 256 * 1024
INSTALL_BUDGET = 40
CONCURRENCY = 3

class AssetError(Exception):
    """Asset fetch or filesystem failure."""


def _folder(root, folder, create=False):
    path = Path(root) / 'www'
    for p in (path, path / folder):
        if p.is_symlink() or (p.exists() and not p.is_dir()):
            raise AssetError('Asset folder is not a regular directory')
        if create:
            p.mkdir(exist_ok=True)
    return path / folder


def _present(root, item):
    _,folder,name,_,aliases = item
    parent = _folder(root, folder)
    for candidate in (name,*aliases):
        p=parent / candidate
        if p.is_symlink():
            raise AssetError('Asset destination is a symbolic link')
        if p.exists():
            if not p.is_file():
                raise AssetError('Asset destination is not a regular file')
            if p.stat().st_size > 0:
                return True
            raise AssetError('Existing empty asset must be removed manually')
    return False


def status(root):
    groups = {}
    for item in MANIFEST:
        source,folder,name,_,_ = item
        group = 'fonts' if folder == 'homestar-fonts' else ('moon' if '/moon-phases/' in source else 'weather')
        row=groups.setdefault(group, {'present':0,'total':0,'blocked':0})
        row['total']+=1
        try:
            row['present']+=int(_present(root,item))
        except (AssetError,OSError):
            row['blocked']+=1
    return groups


def _write(root,item,body):
    if _present(root,item):
        return False
    _,folder,name,_,_=item
    parent=_folder(root,folder,True)
    # Complete the write before making the final name visible; never replace existing data.
    fd,temp=tempfile.mkstemp(prefix='.homestar-',dir=parent)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(body)
            out.flush()
        try:
            os.link(temp,parent/name)
        except FileExistsError:
            return False
        return True
    finally:
        os.unlink(temp)


async def _download(session,item):
    source,_,name,digest,_=item
    async with session.get(SOURCE+quote(source,safe='/'),allow_redirects=False,timeout=aiohttp.ClientTimeout(total=12)) as resp:
        if resp.status!=200 or (resp.content_length and resp.content_length>MAX_BYTES):
            raise AssetError(f'Upstream HTTP {resp.status} or excessive size')
        body=bytearray()
        async for chunk in resp.content.iter_chunked(32768):
            body.extend(chunk)
            if len(body)>MAX_BYTES:
                raise AssetError('Asset exceeds size limit')
    if name.endswith('.gif') and body[:6] not in (b'GIF87a',b'GIF89a') or name.endswith('.woff') and body[:4]!=b'wOFF':
        raise AssetError('Unexpected asset format')
    actual=hashlib.sha1(f'blob {len(body)}\0'.encode()+body).hexdigest()
    if actual!=digest:
        raise AssetError('Upstream file checksum does not match')
    return bytes(body)


async def install(root,session,executor, *, accepted=False):
    if accepted is not True:
        raise AssetError('Explicit personal-use consent is required')
    installed=[]; skipped=[]; failed=[]
    deadline=time.monotonic()+INSTALL_BUDGET
    slots=asyncio.Semaphore(CONCURRENCY)

    async def one(item):
        name=item[2]
        async with slots:
            try:
                if await executor(_present,root,item):
                    skipped.append(name); return
                remaining=deadline-time.monotonic()
                if remaining<=0:
                    failed.append(name); return
                async with asyncio.timeout(min(12,remaining)):
                    body=await _download(session,item)
                (installed if await executor(_write,root,item,body) else skipped).append(name)
            except (AssetError,OSError,aiohttp.ClientError,TimeoutError):
                failed.append(name)

    # Bounded parallelism and a per-run time budget; no arbitrary URLs or archives.
    await asyncio.gather(*(one(item) for item in MANIFEST))
    return {'installed':sorted(installed),'skipped':sorted(skipped),'failed':sorted(failed),'groups':await executor(status,root)}
