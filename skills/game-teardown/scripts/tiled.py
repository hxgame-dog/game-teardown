"""Convert finite Tiled JSON objects to comparable records. Explicit path and layer rules."""
import argparse
import collections
import json
from pathlib import Path
import re
import tempfile


def props(obj):
    return {str(p['name']).strip().lower():p.get('value') for p in obj.get('properties',[])}


def parse(board, layer_filter):
    grids, goals, tutorials, budgets = [], [], [], set()
    for layer in [board]+board['layers']:
        name = layer.get('name','')
        fields = props(layer)
        for k in ['move','moves']:
            if k in fields and fields[k] not in (None,''):
                budgets.add(int(fields[k]))
        if fields.get('popup'):
            tutorials.append(fields['popup'])
        if name.lower() in ('objectives','objective'):
            goals.extend({'gid':o.get('gid'),'count':props(o).get('count')} for o in layer.get('objects',[]))
        if layer.get('type')=='tilelayer' and layer_filter.fullmatch(name):
            data = layer.get('data')
            w,h = layer.get('width',board['width']),layer.get('height',board['height'])
            if not isinstance(data,list) or len(data)!=w*h:
                raise ValueError('需适配该图层的分块或编码')
            grids.append(dict(name=name,width=w,height=h,data=data))
    if len(budgets)>1:
        raise ValueError('存在多套步数，请按游戏规则区分')
    counts = collections.Counter(v & 0x0fffffff for g in grids for v in g['data'] if v)
    return dict(width=board['width'],height=board['height'],moves=next(iter(budgets),None),
                layers=len(grids),tutorial=tutorials,goals=goals,tiles=counts,grids=grids)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('index',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--paths',required=True,help='用命名组 family 和 level 匹配路径')
    p.add_argument('--layers',required=True,help='用于筛选实际棋盘图层的正则')
    args=p.parse_args()
    pattern=re.compile(args.paths,re.I)
    layer_filter=re.compile(args.layers,re.I)
    if args.output.exists() or not {'family','level'}<=pattern.groupindex.keys():
        p.error('请指定新目录与包含 family、level 的匹配表达式')
    rows,issues=[],[]
    keys=set()
    for record in json.loads((args.index/'resources.json').read_text(encoding='utf8')):
        match=pattern.fullmatch(record['path'])
        if not match:
            continue
        key=match['family'],int(match['level'])
        if key in keys:
            raise ValueError('系列与关号未唯一定位，请增加区分字段 '+str(key))
        try:
            raw=(args.index/'objects'/record['sha256']).read_bytes()
            board=json.loads(raw)
            if not isinstance(board,dict) or 'layers' not in board:
                raise ValueError('不是含图层的地图对象')
            row=parse(board,layer_filter)
            if not row['grids']:
                issues.append(dict(path=record['path'],error='没有命中棋盘图层，请检查命名'))
            rows.append(dict(family=key[0],level=key[1],**row,path=record['path'],sha256=record['sha256']))
            keys.add(key)
        except (ValueError,TypeError,KeyError,AttributeError) as exc:
            issues.append(dict(path=record['path'],error=str(exc)[:150]))
    if not rows and not issues:
        p.error('没有匹配到资源，请查阅 resources.json')
    rows.sort(key=lambda r:(r['family'],r['level']))
    summary=dict(families=collections.Counter(r['family'] for r in rows),records=len(rows),
                 distinct=len({r['sha256'] for r in rows}),missing_moves=sum(r['moves'] is None for r in rows),
                 issues=len(issues))
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        stage=Path(temp)/'result'
        stage.mkdir()
        for key,value in [('levels',rows),('coverage',summary),('issues',issues)]:
            (stage/(key+'.json')).write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')),encoding='utf8')
        stage.rename(args.output)
    print(summary)


if __name__=='__main__':
    main()
