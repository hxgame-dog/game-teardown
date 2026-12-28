"""Validate optional report blocks and embed only explicitly listed local pictures."""
import base64
from pathlib import Path
import math
import re


def check(value, reason):
    if not value:
        raise ValueError(reason)


def validate(spec, tables, root, stage):
    pictures = {}
    evidence = spec['evidence']
    for fact in spec.get('facts', []):
        check(fact.get('label') and fact.get('value') not in (None, '') and
              fact.get('refs') and set(fact['refs']) <= evidence.keys(), '概览项需要标题、值和来源')
    seen = set()
    for chapter in spec['chapters']:
        for b in chapter.get('blocks', []):
            name = b['id']
            check(re.fullmatch(r'[A-Za-z0-9_-]{1,60}', name) and name not in seen, '交互编号错误或重复 '+name)
            seen.add(name)
            kind = b.get('type')
            check(kind in ('image', 'timeline', 'matrix', 'compare', 'lookup'), '未知交互 '+name)
            check(b.get('title') and b.get('note') and b.get('refs') and
                  set(b['refs']) <= evidence.keys(), '请说明问题、范围和证据 '+name)
            if kind == 'image':
                path = Path(b['file'])
                target = (root/'media'/path).resolve()
                check(path.name == b['file'] and target.parent == (root/'media').resolve()
                      and target.parent.parent == root and target.is_file(), '只接受 media 内的本地图片 '+name)
                check(b.get('alt') and b.get('origin') and b.get('source'), '请写明图像内容、类型及来源 '+name)
                if b.get('url'):
                    check(re.fullmatch(r'https?://[^\s<>]+', b['url']), '图片出处需为 HTTP(S) 地址')
                mime = {'.png':'png', '.jpg':'jpeg', '.jpeg':'jpeg', '.webp':'webp'}.get(path.suffix.lower())
                buf = target.read_bytes()
                check((mime == 'png' and buf.startswith(b'\x89PNG\r\n\x1a\n')) or
                      (mime == 'jpeg' and buf.startswith(b'\xff\xd8\xff')) or
                      (mime == 'webp' and buf[:4] == b'RIFF' and buf[8:12] == b'WEBP'), '图片格式与扩展名不符 '+name)
                for point in b.get('points', []):
                    check(point.get('label') and point.get('text') and all(
                        type(point.get(f)) in (int,float) and 0 <= point[f] <= 100 for f in ('x','y')),
                        '标注需说明位置（百分比）、名称和因果 '+name)
                pictures[path.name] = 'data:image/'+mime+';base64,'+base64.b64encode(buf).decode()
                (stage/'media').mkdir(exist_ok=True)
                (stage/'media'/path.name).write_bytes(buf)
                continue
            check(b.get('table') in tables, '未知交互数据表 '+name)
            t = tables[b['table']]
            rows = t['rows']
            keys = ['row','column','result'] if kind == 'matrix' else ['label']
            if kind == 'lookup':
                inputs = b.get('inputs')
                check(isinstance(inputs,list) and inputs and all(isinstance(k,str) for k in inputs)
                      and len(inputs) == len(set(inputs)), '试算需提供不重复的输入列 '+name)
            else:
                inputs = [b.get(k) for k in keys]
            fields = b.get('fields', [])
            check(isinstance(fields,list) and fields and all(isinstance(f,str) for f in fields),
                  '交互需要展示字段 '+name)
            check(all(k in t['fields'] for k in inputs) and set(fields) <= set(t['fields']),
                  '交互引用了不存在的列 '+name)
            check(all(all(type(r.get(k)) in (str,int,float,bool) and r[k] != '' for k in inputs)
                      and all(f in r for f in fields) for r in rows), '行内字段不完整 '+name)
            label_keys = inputs[:2] if kind == 'matrix' else inputs
            labels = [tuple(str(r[k]) for k in label_keys) for r in rows]
            check(len(set(labels)) == len(rows), '交互选择项不唯一，请按样本分表或合成唯一标签 '+name)
            if 'refField' in b:
                for row in rows:
                    refs = row.get(b['refField'])
                    check(isinstance(refs,str) and refs.split() and set(refs.split()) <= evidence.keys(),
                          '逐行证据缺失或未注册 '+name)
            if kind == 'timeline' and 'metric' in b:
                values = [r.get(b['metric']) for r in rows]
                check(all(type(v) in (int,float) and math.isfinite(v) and v >= 0 for v in values),
                      '步进度量须为非负有限数字 '+name)
                if 'capacity' in b:
                    check(type(b['capacity']) in (int,float) and b['capacity'] > 0 and
                          max(values) <= b['capacity'], '容量无法覆盖范围 '+name)
            if kind == 'compare':
                check(len(rows) >= 2, '对照至少需要两行 '+name)
            if 'start' in b:
                check(type(b['start']) == int and 0 <= b['start'] < len(rows), '起始位置越界 '+name)
    return pictures
