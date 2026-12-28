"""Build a self-contained Chinese game study, test the result, then package it."""
import argparse
import base64
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
import features

HERE = Path(__file__).resolve().parent


def require(test,message):
    if not test:
        raise ValueError(message)


def encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':'))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def valid_key(key):
    require(isinstance(key,str) and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,70}',key),'非法表名或图号 '+str(key))


def cell(value):
    if isinstance(value,(list,dict)):
        return encode(value)
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
        return "'"+value
    return value


def table_files(stage, key, rows):
    folder = stage/'数据'
    folder.mkdir(exist_ok=True)
    (folder/(key+'.json')).write_text(encode(rows),encoding='utf8')
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with (folder/(key+'.csv')).open('w',encoding='utf-8-sig',newline='') as out:
        csv_out = csv.writer(out)
        csv_out.writerow([cell(k) for k in keys])
        csv_out.writerows([cell(row.get(k)) for k in keys] for row in rows)
    return keys


def dataset(root,spec,stage):
    tables = {}
    for key,table in spec['tables'].items():
        valid_key(key)
        rows = read_json(root/'data'/(key+'.json'))
        require(isinstance(rows,list) and rows and all(isinstance(r,dict) and r for r in rows),key+' 需要非空对象数组')
        columns = table_files(stage,key,rows)
        view = table.get('columns',columns[:8])
        require(view and set(view)<=set(columns),key+' 未知展示列')
        require(table.get('name') and table.get('source'),key+' 缺少表名或来源')
        ids = table.get('key',[])
        if ids:
            keys = [tuple(r[c] for c in ids) for r in rows]
            require(len(keys)==len(set(keys)) and all(None not in k for k in keys),key+' 主键重复或缺失')
        if 'grid' in table:
            grid = table['grid']
            require(ids and grid in columns,key+' 棋盘表需主键和格位列')
            for row in rows:
                for grid_layer in row.get(grid) or []:
                    w,h = grid_layer['width'],grid_layer['height']
                    require(isinstance(w,int) and isinstance(h,int) and min(w,h)>0 and
                            w*h==len(grid_layer['data']),key+' 格位数量异常')
        tables[key] = dict(table,rows=rows,columns=view,fields=columns)
    return tables


def chart_panel(panel,tables):
    rows = tables[panel['table']]['rows']
    kind = panel['type']
    require(panel.get('title'),'图表需要标题')
    require(kind in ('line','bars','table','flow'),'未知图形 '+kind)
    keys = panel['fields']
    require(1<=len(rows)<={'flow':5,'table':9,'line':9,'bars':8}[kind], '请先在派生表中聚合或选取案例')
    require(2<=len(keys)<=4 and (kind=='table' or len(keys)==2),'图列数错误')
    values = [[row[k] for k in keys] for row in rows]
    if kind in ('line','bars'):
        numbers = [r[1] for r in values]
        require(all(type(n) in (int,float) and math.isfinite(n) for n in numbers),'数值图出现缺失或字符串')
        require(kind!='line' or len(numbers)>1,'折线至少两行')
    labels = panel.get('labels',keys)
    require(len(labels)==len(keys),'列名数量错误')
    return dict(panel,values=values,labels=labels)


def build(specfile,stage,tmp):
    root = specfile.parent
    spec = read_json(specfile)
    for field in ['game','version','scope','summary','evidence','tables','chapters']:
        require(spec.get(field),'缺少 '+field)
    require(isinstance(spec['evidence'],dict) and all(spec['evidence'].values()),'证据索引应给出来源说明')
    tables = dataset(root,spec,stage)
    if spec.get('sample'):
        sample = read_json(root/spec['sample'])
        require(sample.get('sha256') and str(spec['version']) in {str(sample['version']),str(sample.get('version_name'))},
                '报告与安装包版本不一致')
        spec['identity'] = sample
        (stage/'sample.json').write_text(encode(sample),encoding='utf8')
    pictures = features.validate(spec,tables,root,stage)
    plots = []
    seen = set()
    for chapter in spec['chapters']:
        require(chapter.get('title') and chapter.get('findings'),'章节需要标题和有出处的分析')
        for entry in chapter['findings']:
            require(entry['kind'] in ['包内配置','实玩观察','静态调用','公开资料','派生统计','设计推断','待验证'],entry['kind'])
            require(entry.get('text') and entry.get('refs') and set(entry['refs'])<=spec['evidence'].keys(),'结论缺少可查来源')
        require(set(chapter.get('tables',[]))<=tables.keys(),'章节表名不存在')
        for f in chapter.get('figures',[]):
            n = f['id']
            valid_key(n)
            require(n not in seen and f.get('title') and f.get('note') and f.get('scope'),'图号重复或缺少标题、读图说明、范围')
            seen.add(n)
            require(f.get('refs') and set(f['refs'])<=spec['evidence'].keys(),'图缺少来源 '+n)
            plot = dict(f,game=spec['game'],version=spec['version'])
            if f.get('custom'):
                svg = (root/'custom'/(n+'.svg')).read_text(encoding='utf8')
                require(not re.search(r'<\s*(?:script|foreignObject|image|iframe|object|embed|a)\b|on\w+\s*=|(?:href|src)\s*=\s*["\'](?!#)|@import|<!ENTITY|url\(\s*[^#]',svg,re.I),'自定义图只接受自包含静态 SVG')
                plot['svg'] = svg
            else:
                require(len(f['panels'])==2 and len(f['metrics'])==3,'标准图需要两块图表和三个摘要数值')
                plot['panels'] = [chart_panel(p,tables) for p in f['panels']]
                plot['metrics'] = []
                for m in f['metrics']:
                    i=m.get('row',0)
                    require(type(i) is int and i>=0 and m.get('label'),'摘要需要有效行号和标题')
                    value=tables[m['table']]['rows'][i][m['field']]
                    require(type(value) in (str,int,float) and value!='','摘要值缺失或类型错误 '+n)
                    plot['metrics'].append([m['label'],value,m.get('unit','')])
                plot['source'] = ' · '.join(dict.fromkeys(p['table']+'.json' for p in f['panels']+f['metrics']))
            plots.append(plot)
    require(plots,'先以可核实内容制作研究图')
    figures = stage/'系统图-4K'
    figures.mkdir()
    jobs = tmp/'plots.json'
    jobs.write_text(encode(plots),encoding='utf8')
    renderer = ['node',str(HERE/'render.cjs')]
    subprocess.run(renderer+['draw',str(jobs),str(figures)],check=True,timeout=90+20*len(plots))
    images = {}
    for plot in plots:
        n = plot['id']
        png = (figures/(n+'.png')).read_bytes()
        require(png.startswith(b'\x89PNG\r\n\x1a\n') and struct.unpack('>II',png[16:24])==(3840,2160),'PNG 尺寸异常 '+n)
        images[n] = base64.b64encode(png).decode()
    template = (HERE.parent/'assets/report.html').read_text(encoding='utf8')
    for tag,filename in [('__JOURNAL__','journal.css'),('__INTERACTIONS__','interactions.js')]:
        template = template.replace(tag,(HERE.parent/'assets'/filename).read_text(encoding='utf8'))
    data = encode(dict(spec,tables=tables,images=images,pictures=pictures)).replace('<',r'\u003c')
    page = stage/'研究报告.html'
    page.write_text(template.replace('__PAYLOAD__',data),encoding='utf8')
    subprocess.run(renderer+['check',str(page),str(len(plots))],check=True,timeout=120+len(plots)*3)
    (stage/'研究定义.json').write_text(encode(spec),encoding='utf8')
    checksums = {f.relative_to(stage).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
                 for f in stage.rglob('*') if f.is_file()}
    (stage/'sha256.json').write_text(encode(checksums),encoding='utf8')
    archive = tmp/'资料包.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for file in sorted(stage.rglob('*')):
            if file.is_file():
                z.write(file,file.relative_to(stage))
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None and all(hashlib.sha256(z.read(k)).hexdigest()==h for k,h in checksums.items()),'交付压缩包校验失败')
    shutil.move(archive,stage/archive.name)
    print('Verified',len(plots),'4K PNG/SVG pairs,',len(tables),'tables, HTML and ZIP')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('study',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    if args.output.exists():
        p.error('请指定新的交付目录')
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        tmp = Path(temp).resolve()
        stage = tmp/'result'
        stage.mkdir()
        build(args.study.resolve(),stage,tmp)
        stage.rename(args.output)
