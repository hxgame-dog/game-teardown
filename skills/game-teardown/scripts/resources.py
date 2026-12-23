"""Index all APK entries and collect selected game-design data into an isolated work folder."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile
from zipfile import ZipFile

from sample import digest

DESIGN = r'level|stage|board|quest|mission|item|tutor|shop|store|iap|offer|econom|currenc|reward|event|catalog|localiz|gameplay|difficul|journey|chapter|battle|collect|balance|kitchen|upgrade|recipe|pricing|prop|monster|skill|power.?card|card.?pack|pass_|pinata|safe.?cracker|museum|tetris|boost|season|gacha|lottery|bundle.?config|spawner|goods|roadmap|challenge|purchase|\.csv$'
TEXT = ('.json','.csv','.xml','.txt','.tsv','.plist','.yaml','.jsonl','.bytes','.db','.sqlite','.lua')
LIMIT = 128*1024*1024


def encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')


def run(sample, dest, match, unity):
    info = json.loads((sample/'sample.json').read_text(encoding='utf8'))
    indexed, hits, issues, warnings, manager, hints = [], [], [], [], {}, set()
    blobs = dest/'objects'
    blobs.mkdir()
    if unity:
        import UnityPy

    def save(ref, name, kind, data, object_id=None):
        sha = hashlib.sha256(data).hexdigest()
        path = blobs/sha
        if not path.exists():
            path.write_bytes(data)
        hits.append(dict(ref, path=name, kind=kind, object=object_id, sha256=sha, size=len(data)))

    def issue(ref, exc):
        issues.append(dict(ref, error=type(exc).__name__, detail=str(exc)[:180]))

    for part in info['parts']:
        path = sample/'apks'/part['file']
        if digest(path) != part['sha256']:
            raise ValueError('分包指纹变化，请重新核验')
        with ZipFile(path) as z:
            for f in z.infolist():
                if f.is_dir():
                    continue
                ref = {'apk':part['file'], 'entry':f.filename}
                indexed.append(dict(ref, size=f.file_size))
                name = f.filename.lower()
                for token, engine in [('libunity.so','Unity'),('assets/bin/data/','Unity'),('libcocos','Cocos'),
                                      ('libunreal','Unreal'),('libue4','Unreal'),('libgodot','Godot'),('libflutter','Flutter')]:
                    if token in name:
                        hints.add(engine)
                if unity and name.endswith('/globalgamemanagers') and f.file_size<=LIMIT:
                    try:
                        env = UnityPy.load(z.read(f))
                        for obj in env.objects:
                            if obj.type.name != 'ResourceManager':
                                continue
                            for key,pointer in obj.read().m_Container:
                                if pointer.m_FileID:
                                    target = obj.assets_file.externals[pointer.m_FileID-1].path
                                    manager[Path(target).name] = key
                    except Exception as exc:
                        issue(ref, exc)
    for part in info['parts']:
        with ZipFile(sample/'apks'/part['file']) as z:
            for f in z.infolist():
                name = f.filename
                if f.is_dir() or not name.lower().startswith(('assets/','res/raw/','res/xml/')):
                    continue
                ref = {'apk':part['file'], 'entry':name}
                basename = Path(name).name
                key = manager.get(basename,'')
                selected = bool(match.search(key or name))
                is_asset = name.lower().endswith(('.unity3d','.bundle','.assets')) or re.fullmatch('[a-fA-F0-9]{32}',basename)
                if f.file_size > LIMIT:
                    if selected or is_asset:
                        issue(ref, ValueError('单条超过 128 MiB，需分批处理'))
                    continue
                if name.lower().endswith(TEXT) and selected:
                    save(ref,name,'file',z.read(f))
                elif unity and (key or is_asset):
                    if key and not selected:
                        continue
                    try:
                        env = UnityPy.load(z.read(f))
                        paths = {p.m_PathID:k for k,p in env.container.items()}
                        for obj in env.objects:
                            kind = obj.type.name
                            if kind not in ('TextAsset','MonoBehaviour'):
                                continue
                            try:
                                logical = key or paths.get(obj.path_id,'')
                                if kind=='TextAsset':
                                    text = obj.read()
                                    logical = logical or text.m_Name
                                    if match.search(logical or name):
                                        value = text.m_Script.encode('utf8','surrogateescape')
                                        save(ref,logical,kind,value,str(obj.path_id))
                                elif selected or (logical and match.search(logical)):
                                    tree = obj.read_typetree()
                                    try:
                                        value=encode(tree)
                                    except ValueError:
                                        # Animation curves can use +/-Infinity slopes. Preserve without guessing numeric values.
                                        markers=Counter()
                                        def tag(token):
                                            markers[token]+=1
                                            return {'$nonfinite':token}
                                        value=encode(json.loads(json.dumps(tree),parse_constant=tag))
                                        if markers:
                                            warnings.append(dict(ref,object=str(obj.path_id),nonfinite=markers))
                                    save(ref,logical or tree.get('m_Name') or name,kind,value,str(obj.path_id))
                            except Exception as exc:
                                issue(dict(ref,object=str(obj.path_id),kind=kind,logical=key or paths.get(obj.path_id,'')),exc)
                    except Exception as exc:
                        issue(ref,exc)
    summary = dict(sample_sha256=info['sha256'], engines=sorted(hints), entries=len(indexed),
                   unity_scan=unity, mapped=len(manager), selected=len(hits), distinct=len(set(x['sha256'] for x in hits)),
                   by_type=Counter(x['kind'] for x in hits), unreadable=len(issues),warnings=len(warnings),selection=match.pattern)
    for stem,value in [('index',indexed),('resources',hits),('issues',issues),('warnings',warnings),('summary',summary),('paths',manager)]:
        (dest/(stem+'.json')).write_bytes(encode(value))
    print({k:v for k,v in summary.items() if k!='selection'})


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('sample',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--unity',action='store_true')
    p.add_argument('--match',default=DESIGN,help='筛选设计对象的路径正则。默认按常见主题筛选')
    args = p.parse_args()
    if args.output.exists():
        p.error('请选择新的资源索引目录')
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        stage = Path(tmp)/'index'
        stage.mkdir()
        run(args.sample,stage,re.compile(args.match,re.I),args.unity)
        stage.rename(args.output)
