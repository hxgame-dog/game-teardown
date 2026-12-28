/* Local-only SVG rasterization and offline delivery checks. */
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const bundled = path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const {chromium} = require(require.resolve('playwright', {paths:[process.cwd(),__dirname,path.dirname(bundled)]}));
const chrome = process.env.GAME_STUDY_CHROME || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/chromium','/usr/bin/google-chrome'].find(p=>fs.existsSync(p));

function drawChart(spec) {
  const ns = 'http://www.w3.org/2000/svg';
  const ink = '#142847', muted = '#49617d', purple = '#2649b5', green = '#167964';
  const doc = document.createElementNS(ns,'svg');
  document.body.replaceChildren(doc);
  function node(name, attrs) {
    const obj = document.createElementNS(ns,name);
    for(const [k,v] of Object.entries(attrs)) obj.setAttribute(k,v);
    doc.append(obj);
    return obj;
  }
  doc.setAttribute('xmlns',ns);
  doc.setAttribute('width','1920');
  doc.setAttribute('height','1080');
  doc.setAttribute('viewBox','0 0 1920 1080');
  doc.setAttribute('font-family','PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif');
  function box(x,y,width,height,fill,rx=0,stroke='none') {
    node('rect',{x,y,width,height,fill,rx,stroke});
  }
  function line(x,y,x2,y2,stroke='#ded9e8') {
    node('line',{x1:x,y1:y,x2,y2,stroke,'stroke-width':1.3});
  }
  function label(x,y,value,size,limit,color=ink,weight=500,align='start') {
    const t=node('text',{x,y,'font-size':size,'font-weight':weight,'text-anchor':align,fill:color});
    t.textContent=value==null?'—':String(value);
    const width=t.getComputedTextLength();
    if (width>limit) {
      const scaled = Math.floor(size*limit/width);
      assertSize(scaled>=Math.min(15,size) && scaled>=size*0.7,'文字过长，请缩短 '+t.textContent);
      t.setAttribute('font-size',scaled);
    }
    return t;
  }
  function assertSize(ok,message) {
    if(!ok) throw Error(spec.id+' '+message);
  }
  const number=v=>typeof v==='number'?v.toLocaleString('zh-CN',{maximumFractionDigits:6}):v;
  function panel(p,x,color,tint) {
    const w=824, rows=p.values, count=rows.length;
    box(x-30,339,884,535,'white',22,'#d5dfed');
    label(x,394,p.title,27,w,ink,700);
    line(x,417,x+w,417);
    const step=360/count;
    if(p.type==='table'){
      const cw=w/p.labels.length;
      p.labels.forEach((s,j)=>label(x+cw*j,457,s,19,cw-10,muted,600));
      rows.forEach((r,i)=>{
        const height=356/count, y=476+height*i;
        if(i%2===0) box(x-8,y,w+16,height,tint,5);
        r.forEach((v,j)=>label(x+cw*j,y+height/2+7,number(v),21,cw-12,j?ink:color,j?500:650));
      });
    } else if(p.type==='flow'){
      rows.forEach(([title,detail],i)=>{
        const y=448+step*i;
        box(x,y,212,step-10,tint,12);
        label(x+106,y+step/2+3,title,23,190,color,650,'middle');
        label(x+240,y+step/2+3,detail,22,w-244);
        if(i<count-1) line(x+106,y+step-10,x+106,y+step,color);
      });
    } else {
      const values=rows.map(r=>r[1]), hi=Math.max(0,...values),lo=Math.min(0,...values);
      const fraction=v=>(v-lo)/(hi-lo||1);
      const fmt=v=>number(v)+(p.unit||'');
      if(p.type==='bars'){
        const pos=v=>x+182+fraction(v)*492;
        line(pos(0),444,pos(0),828);
        rows.forEach(([title,n],i)=>{
          const y=450+(i+0.5)*step;
          label(x,y+7,title,20,168,muted);
          box(Math.min(pos(0),pos(n)),y-10,Math.abs(pos(n)-pos(0)),20,color,5);
          label(x+w,y+7,fmt(n),21,130,color,650,'end');
        });
      } else {
        const X=i=>x+(i+0.5)*w/count, Y=v=>751-fraction(v)*249;
        for(const v of [0,0.25,0.5,0.75,1])line(x,751-v*249,x+w,751-v*249);
        node('polyline',{points:values.map((v,i)=>X(i)+','+Y(v)).join(' '),fill:'none',stroke:color,'stroke-width':4});
        rows.forEach(([title,n],i)=>{
          node('circle',{cx:X(i),cy:Y(n),r:7,fill:color});
          label(X(i),Y(n)-21,fmt(n),22,w/count-6,color,650,'middle');
          label(X(i),801,title,18,w/count-2,muted,500,'middle');
        });
      }
    }
  }
  box(0,0,1920,1080,'#f8f7f3');
  label(64,52,spec.game+'  /  SYSTEM STUDY',19,1270,purple,650);
  label(64,117,spec.title,47,1460,ink,700);
  label(1856,100,spec.id+'  /  '+spec.version,22,288,purple,650,'end');
  label(64,164,spec.note,23,1792,muted);
  spec.metrics.forEach(([key,value,unit],i)=>{
    const x=64+i*604;
    box(x,198,584,115,'white',18,'#d5dfed');
    label(x+24,238,key,19,532,muted);
    label(x+24,289,number(value)+unit,38,532,[purple,green,'#af681b'][i],700);
  });
  panel(spec.panels[0],94,purple,'#eaf0fc');
  panel(spec.panels[1],1002,green,'#edf6f1');
  box(64,900,1792,63,'#e5ebf6',12);
  label(88,940,spec.scope,20,1744);
  line(64,987,1856,987);
  label(64,1031,'来源　'+spec.refs.join(' / ')+'   ·   '+spec.source,17,1620,muted);
  label(1856,1031,'4K',18,70,muted,600,'end');
  return new XMLSerializer().serializeToString(doc);
}

async function draw(page,jobs,folder){
  await page.setViewportSize({width:1920,height:1080});
  for(const spec of JSON.parse(fs.readFileSync(jobs,'utf8'))){
    const svg=spec.svg || await page.evaluate(drawChart,spec);
    const file=path.join(folder,spec.id);
    fs.writeFileSync(file+'.svg',svg);
    const src='data:image/svg+xml;base64,'+Buffer.from(svg).toString('base64');
    await page.setContent('<style>*{margin:0}img{display:block;width:1920px;height:1080px}</style><img src="'+src+'">');
    await page.locator('img').evaluate(async img=>{
      await img.decode();
      if(Math.abs(img.naturalWidth/img.naturalHeight-16/9)>0.001)throw Error('SVG 需为 16:9');
    });
    await page.screenshot({path:file+'.png',scale:'device'});
  }
}

async function check(page,file,count){
  const errors=[];
  page.on('pageerror',err=>errors.push(err.message));
  page.on('request',r=>{if(/^https?:/.test(r.url())) errors.push(r.url());});
  await page.goto(pathToFileURL(file).href);
  for(const width of [390,1280]){
    await page.setViewportSize({width,height:844});
    const result=await page.evaluate(async()=>{
      const figures=[...document.querySelectorAll('figure img')];
      for(const img of figures){
        img.loading='eager';
        await img.decode();
        if(img.naturalWidth!==3840 || img.naturalHeight!==2160) throw Error('丢失 4K 原图');
      }
      return [document.documentElement.scrollWidth<=innerWidth,figures.length];
    });
    assert.deepEqual(result,[true,Number(count)]);
    await page.locator('figure button').first().click();
    await page.locator('#zoom').click();
    assert.ok(await page.locator('dialog .full').count());
    await page.locator('#right').click();
    assert.equal(await page.locator('#viewer img').getAttribute('alt'),await page.evaluate(()=>plates[1%plates.length].img.alt));
    await page.keyboard.press('Escape');
    await page.evaluate(async()=>{
      const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
      for(const img of document.querySelectorAll('.poster img')){
        img.loading='eager';await img.decode();assert(img.naturalWidth>0,'截图解码失败');
      }
      for(const box of document.querySelectorAll('.panel')){
        const kind=box.dataset.type;
        if(kind==='timeline'){
          const slider=box.querySelector('input');
          for(const n of [slider.max,'0']){
            slider.value=n;slider.dispatchEvent(new Event('input'));
            assert(box.querySelector('.focus').dataset.index===n,'回放首末步异常');
          }
        }
        if(kind==='matrix'||kind==='image'){
          const btn=Array.from(box.querySelectorAll(kind==='matrix'?'.matrix button':'.pin')).at(-1);
          if(btn){
            btn.click();
            assert(btn.getAttribute('aria-pressed')==='true'&&box.querySelector('.focus').textContent,'图文切换失败');
          }
        }
        if(kind==='lookup'){
          const select=box.querySelector('select'), saved=select.value;
          select.selectedIndex=select.options.length-1;select.dispatchEvent(new Event('change'));
          assert(box.querySelector('.focus').textContent,'试算条件没有反馈');
          select.value=saved;select.dispatchEvent(new Event('change'));
        }
        if(kind==='compare'){
          const selectors=box.querySelectorAll('select');
          selectors[1].value=selectors[0].value;selectors[1].dispatchEvent(new Event('change'));
          assert(!box.querySelector('.diff'),'相同行不应标差异');
        }
        const lookup=box.querySelector('.inspect');
        if(lookup){
          lookup.click();
          const detail=JSON.parse(document.getElementById('detail').textContent);
          assert(rows.some(r=>JSON.stringify(r)===JSON.stringify(detail)),'原始记录跳转异常');
        }
      }
      assert(document.documentElement.scrollWidth<=innerWidth,'图文交互产生横向溢出');
    });
    if(await page.locator('.poster img').count()){
      await page.locator('.poster img').first().focus();
      await page.keyboard.press('Enter');
      assert.ok(await page.locator('dialog').isVisible());
      assert.equal(await page.locator('#viewer img').getAttribute('alt'),await page.locator('.poster img').first().getAttribute('alt'));
      await page.keyboard.press('Escape');
    }
    await page.locator('#table').selectOption({index:0});
    await page.locator('#filter').fill('⟪不应命中⟫');
    assert.equal(await page.locator('tbody tr').count(),0);
    await page.locator('#filter').fill('');
    assert.ok(await page.locator('tbody tr').count());
    await page.locator('tbody tr button').first().click();
    assert.ok((await page.locator('#detail').innerText()).length);
    const cases=await page.evaluate(()=>Object.entries(study.tables).filter(([,t])=>t.grid).map(([key,t])=>{
      const last=t.key.at(-1), freq=new Map();
      for(const r of t.rows)freq.set(r[last],(freq.get(r[last])||0)+1);
      const sample=t.rows.find(r=>r[t.grid]?.length&&freq.get(r[last])>1)||t.rows.find(r=>r[t.grid]?.length);
      return {key,id:sample?.[last],peers:freq.get(sample?.[last])};
    }));
    for(const {key,id,peers} of cases){
      if(id==null || !/^\d+$/.test(String(id)))continue;
      await page.locator('#table').selectOption(key);
      await page.locator('#filter').fill(String(id));
      assert.equal(await page.locator('tbody tr').count(),Math.min(30,peers));
      await page.locator('tbody tr button').first().click();
      const choose=page.locator('#compare select[aria-label="同号对照"]');
      assert.equal(await choose.locator('option').count(),peers);
      if(peers>1)assert.equal(await page.locator('#compare .card').count(),2);
      if(peers>1)await choose.selectOption({index:0});
      const cell=page.locator('.grid button').first();
      if(await cell.count()){
        await cell.click();
        assert.match(await page.locator('#compare').innerText(),/\(0, 0\)/);
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
  }
  for(const type of ['csv','json']){
    const download=page.waitForEvent('download');
    await page.locator('#'+type).click();
    const file=await (await download).path();
    assert.ok(fs.statSync(file).size>2);
    if(type==='json') assert.equal(JSON.parse(fs.readFileSync(file,'utf8')).length,await page.evaluate(()=>rows.length));
  }
  assert.deepEqual(errors,[]);
}

(async()=>{
  const [mode,input,output]=process.argv.slice(2);
  const browser=await chromium.launch({executablePath:chrome,headless:true});
  try{
    const page=await browser.newPage({deviceScaleFactor:mode==='draw'?2:1,offline:true});
    page.setDefaultTimeout(12000);
    if(mode==='draw') await draw(page,input,output);
    else if(mode==='check') await check(page,input,output);
    else throw Error('请选择 draw 或 check');
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
