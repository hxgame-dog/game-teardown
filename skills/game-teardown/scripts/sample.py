"""Inspect a public Android sample without executing its contents. Python 3.9+."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit

GIB = 1024**3


def public_source(url):
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
        raise ValueError('需要公开 HTTPS 地址')
    return urlunsplit(('https', parts.netloc, parts.path, '', ''))


def inspect_link(url):
    safe = public_source(url)
    p = urlsplit(url)
    app = None
    if p.hostname == 'play.google.com':
        app = parse_qs(p.query).get('id', [''])[0]
        if not re.fullmatch(r'[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+', app):
            raise ValueError('请先解析到 Play 商品详情页')
        safe = 'https://play.google.com/store/apps/details?id=' + app
    return {'product': safe, 'package': app}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def sdk_exe(name):
    executable = shutil.which(name)
    if executable:
        return executable
    paths = [Path.home()/'Library/Android/sdk', Path.home()/'Android/Sdk']
    for key in ('ANDROID_HOME', 'ANDROID_SDK_ROOT'):
        if os.getenv(key):
            paths.insert(0, Path(os.environ[key]))
    for sdk in paths:
        versions = list((sdk/'build-tools').glob('*/'+name))
        if versions:
            return str(max(versions, key=lambda p: tuple(map(int, re.findall(r'\d+', p.parent.name)))))
    raise RuntimeError('找不到 Android SDK Build Tools 中的 '+name)


def run(*cmd):
    env = dict(os.environ)
    jbr = Path('/Applications/Android Studio.app/Contents/jbr/Contents/Home')
    if not env.get('JAVA_HOME') and jbr.is_dir():
        env['JAVA_HOME'] = str(jbr)
    proc = subprocess.run(cmd, env=env, capture_output=True, timeout=180)
    if proc.returncode:
        raise RuntimeError(cmd[0]+' 校验失败 '+proc.stderr.decode(errors='replace')[:450])
    return proc.stdout.decode(errors='replace')


def verify_apk(path):
    badging = run(sdk_exe('aapt2'), 'dump', 'badging', str(path))
    package_line = next(s for s in badging.splitlines() if s.startswith('package:'))
    fields = dict(re.findall(r"(\w+)='([^']*)'", package_line))
    output = run(sdk_exe('apksigner'), 'verify', '--print-certs', str(path))
    certs = sorted(set(re.findall(r'Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})', output)))
    if not certs:
        raise ValueError('未取得签名证书')
    return {'package': fields['name'], 'version': fields['versionCode'],
            'version_name': fields.get('versionName'), 'split': fields.get('split'),
            'cert_sha256': certs, 'sha256': digest(path)}


def check_zip(z):
    files = z.infolist()
    if len(files) > 250000 or sum(f.file_size for f in files) > 10*GIB:
        raise ValueError('样本过大，先核实解压空间并分卷分析')
    if len({f.filename for f in files}) != len(files):
        raise ValueError('发现重复的归档路径')
    if any(f.flag_bits & 1 for f in files):
        raise ValueError('存在受保护的文件，请获取可读样本')
    bad = z.testzip()
    if bad:
        raise ValueError('CRC 错误 '+bad)


def inspect_package(source, stage, expected, version):
    apks = stage/'apks'
    apks.mkdir()
    with zipfile.ZipFile(source) as outer:
        check_zip(outer)
        single = 'AndroidManifest.xml' in outer.namelist()
        names = ['base.apk'] if single else [p for p in outer.namelist() if p.lower().endswith('.apk')]
        if not names:
            raise ValueError('归档里没有 Android APK')
        if not single and 'manifest.json' in outer.namelist():
            manifest = json.loads(outer.read('manifest.json'))
            declared = {e['file'] for e in manifest.get('split_apks', []) if 'file' in e}
            if declared and declared != set(names):
                raise ValueError('分包清单与归档内 APK 不一致')
        parts = []
        for i, name in enumerate(names):
            path = apks/f'{i:03}.apk'
            if single:
                shutil.copyfile(source, path)
            else:
                with outer.open(name) as src, path.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
                with zipfile.ZipFile(path) as z:
                    check_zip(z)
            item = verify_apk(path)
            parts.append(dict(item, file=path.name, original=name))
        base = next((p for p in parts if not p['split']), None)
        if not base or len({p['split'] for p in parts}) != len(parts):
            raise ValueError('请选取包含一个主包且分包名称唯一的同一套安装文件')
        for key in ['package', 'version', 'cert_sha256']:
            if any(p[key] != base[key] for p in parts):
                raise ValueError('分包身份不一致 '+key)
        if expected and base['package'] != expected:
            raise ValueError('包名与产品不匹配 '+base['package'])
        if version and version not in (base['version'], base['version_name']):
            raise ValueError('版本不符合要求 '+base['version'])
        return {key:base[key] for key in ['package','version','version_name','cert_sha256']} | {
            'parts':parts, 'other_payloads':[n for n in outer.namelist() if n.lower().endswith(('.obb','.zip'))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('link')
    parser.add_argument('--output',type=Path)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument('--file',type=Path)
    sources.add_argument('--download')
    parser.add_argument('--source',help='本地包的实际公开出处')
    parser.add_argument('--package')
    parser.add_argument('--version')
    args = parser.parse_args()
    link = inspect_link(args.link)
    if not args.download and not args.file:
        print(json.dumps(link,ensure_ascii=False))
        return
    if not args.output or args.output.exists():
        parser.error('请指定新的 --output 目录，避免覆盖旧样本')
    if link['package'] and args.package and args.package != link['package']:
        parser.error('Play ID 和预期包名冲突')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        stage = Path(tmp)/'sample'
        stage.mkdir()
        source = args.file
        if args.download:
            public_source(args.download)
            source = stage/'package.zip'
            run('curl','--fail','--silent','--show-error','--location','--max-redirs','6',
                '--proto','=https','--proto-redir','=https','--max-filesize',str(5*GIB),
                '--retry','2','--output',str(source),'--',args.download)
        if not zipfile.is_zipfile(source):
            raise ValueError('响应不是安装包，检查是否为 HTML 下载页或跳转提示')
        info = inspect_package(source,stage,link['package'] or args.package,args.version)
        origin = args.download or args.source
        info.update(product=link['product'], origin=public_source(origin) if origin else '本地文件',
                    bytes=source.stat().st_size, sha256=digest(source))
        (stage/'sample.json').write_text(json.dumps(info,ensure_ascii=False,indent=2), encoding='utf8')
        stage.rename(args.output)
        print(info['package'], info['version'], len(info['parts']), 'APKs', info['sha256'])


if __name__=='__main__':
    main()
