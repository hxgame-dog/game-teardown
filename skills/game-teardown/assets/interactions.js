// Use the same rows for the report, the interactive modules and the downloads.
function openRow(id,row){
  table.value=id;
  reset();
  page=Math.floor(meta.rows.indexOf(row)/pageSize);
  render();
  showRecord(row);
  const target=meta.grid?byId('compare'):byId('detail');
  location.hash=target.id;
  target.scrollIntoView({block:'start'});
}
function showFields(dest,b,row,title,other){
  dest.replaceChildren();
  el(dest,'h4',title);
  for(const key of b.fields){
    const p=el(dest,'p');
    el(p,'b',key+'　');
    const value=row[key]==null?'未记录':format(row[key]);
    p.append(value);
    if(other && format(other[key])!==format(row[key]))p.className='diff';
  }
  if(b.refField)cites(dest,row[b.refField].trim().split(/\s+/));
  el(dest,'button','查看这条原始记录 ↘','inspect').onclick=()=>openRow(b.table,row);
}
function picture(box,b){
  const wrap=el(box,'div',null,'bracket');
  const poster=el(wrap,'div',null,'poster');
  const img=el(poster,'img');
  img.tabIndex=0;img.role='button';img.alt=b.alt;
  img.setAttribute('aria-label','放大 · '+b.alt);
  img.src=study.pictures[b.file];img.loading='lazy';
  const fig={id:b.id,title:b.title,file:b.file};
  const n=plates.push({img,fig})-1;
  img.onclick=()=>openImage(n);
  img.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();img.click()}};
  const right=el(wrap,'div');
  el(right,'b',b.origin);
  const points=b.points||[];
  if(points.length){
    const tabs=el(right,'div',null,'rail'), desc=el(right,'div',null,'focus');
    desc.setAttribute('aria-live','polite');
    const controls=[];
    for(const [i,p] of points.entries()){
      const dot=el(poster,'button',i+1,'pin');
      dot.style.left='clamp(16px, '+p.x+'%, 100% - 16px)';
      dot.style.top='clamp(16px, '+p.y+'%, 100% - 16px)';
      dot.setAttribute('aria-label',p.label);
      const key=el(tabs,'button',(i+1)+' · '+p.label);
      controls.push(dot,key);
      key.onclick=dot.onclick=()=>{
        for(const v of controls)v.setAttribute('aria-pressed',String(v===dot||v===key));
        desc.textContent=p.text;
      };
    }
    controls[0].click();
  }else el(right,'p',b.alt);
  const cap=el(right,'div',null,'note');
  if(b.url){
    const a=el(cap,'a',b.source+' ↗');
    a.href=b.url;a.target='_blank';a.rel='noopener noreferrer';
  }else cap.textContent=b.source;
  el(right,'button','查看原图 ↗').onclick=img.onclick;
}
function timeline(box,b,data){
  const controls=el(box,'div',null,'rail');
  const prev=el(controls,'button','← 上一步');
  const range=el(controls,'input');range.type='range';range.min=0;range.max=data.length-1;range.step=1;
  range.setAttribute('aria-label',b.title+' · 拖动选择步骤');
  const next=el(controls,'button','下一步 →');
  const live=el(box,'div',null,'focus');
  live.setAttribute('aria-live','polite');
  function move(index){
    const row=data[index];
    range.value=index;
    prev.disabled=index===0;next.disabled=index===data.length-1;
    const tag=b.label+' '+format(row[b.label]);
    range.setAttribute('aria-valuetext',tag);
    showFields(live,b,row,tag+'　·　'+(index+1)+' / '+data.length);
    live.dataset.index=index;
    if(b.metric){
      const v=row[b.metric], cap=b.capacity;
      const left=index? v-data[index-1][b.metric]:null;
      const delta=left===null?'起点':(left>0?'+':'')+Number(left.toFixed(6));
      el(live,'p',b.metric+'　'+v+(cap?' / '+cap:'')+'　·　'+delta);
      if(cap)el(el(live,'div',null,'gauge'),'i').style.width=100*v/cap+'%';
    }
  }
  prev.onclick=()=>move(+range.value-1);
  next.onclick=()=>move(+range.value+1);
  range.oninput=()=>move(+range.value);
  move(b.start||0);
}
function matrix(box,b,data){
  const wrap=el(box,'div',null,'bracket');
  const grid=el(el(wrap,'div',null,'scroll'),'div',null,'matrix');
  const panel=el(wrap,'div',null,'focus');
  panel.setAttribute('aria-live','polite');
  const axis=k=>[...new Set(data.map(row=>String(row[k])))];
  const cols=axis(b.column), entries=new Map();
  for(const row of data){
    const id=String(row[b.row]);
    if(!entries.has(id))entries.set(id,new Map());
    entries.get(id).set(String(row[b.column]),row);
  }
  grid.style.gridTemplateColumns='minmax(53px,.9fr) repeat('+cols.length+',minmax(58px,1fr))';
  grid.style.width='max(100%, '+(53+cols.length*63)+'px)';
  el(grid,'strong',b.row+' / '+b.column);
  for(const k of cols)el(grid,'strong',k);
  const buttons=new Map();
  for(const [label,values] of entries){
    el(grid,'strong',label);
    for(const col of cols){
      const row=values.get(col);
      if(!row){el(grid,'span','无记录','missing');continue}
      const btn=el(grid,'button',row[b.result]);
      btn.setAttribute('aria-label',[label,col,row[b.result]].join(' · '));
      btn.onclick=()=>{
        for(const v of buttons.values())v.setAttribute('aria-pressed',String(v===btn));
        showFields(panel,b,row,label+' × '+col+'　·　'+row[b.result]);
      };
      buttons.set(row,btn);
    }
  }
  buttons.get(data[b.start||0]).click();
}
function compareRows(box,b,data){
  const rail=el(box,'div',null,'rail'),wrap=el(box,'div',null,'bracket pair');
  const selects=[],views=[];
  for(const name of ['A','B']){
    const select=el(el(rail,'label','情景 '+name),'select');
    for(const [i,row] of data.entries())option(select,i,row[b.label]);
    selects.push(select);views.push(el(wrap,'div',null,'card'));
  }
  function change(){
    const current=selects.map(s=>data[s.value]);
    for(const i of [0,1])showFields(views[i],b,current[i],(i?'B':'A')+'　'+current[i][b.label],current[1-i]);
  }
  selects[0].selectedIndex=b.start||0;
  selects[1].selectedIndex=(selects[0].selectedIndex+1)%data.length;
  for(const select of selects)select.onchange=change;
  change();
  el(box,'small','浅黄色标出不同的字段。仅比较表内记录，不外推未提供的情景。','note');
}
function lookupRule(box,b,data){
  const controls=el(box,'div',null,'rail inputs');
  const result=el(box,'div',null,'focus');
  result.setAttribute('aria-live','polite');
  const selectors=b.inputs.map(k=>{
    const s=el(el(controls,'label',k),'select');
    for(const v of new Set(data.map(r=>String(r[k]))))option(s,v,v);
    s.value=String(data[b.start||0][k]);
    return s;
  });
  const key=values=>JSON.stringify(values.map(String));
  const index=new Map(data.map(r=>[key(b.inputs.map(k=>r[k])),r]));
  function update(){
    const row=index.get(key(selectors.map(s=>s.value)));
    if(row)showFields(result,b,row,b.inputs.map(k=>k+' '+row[k]).join('　·　'));
    else result.textContent='这一组条件没有记录，暂不推算。';
  }
  for(const s of selectors)s.onchange=update;
  update();
}
function presentBlocks(){
  const guide=byId('guide');
  for(const f of study.facts||[]){
    const tile=el(byId('facts'),'div');
    el(tile,'small',f.label);
    cites(tile,f.refs);
    el(tile,'strong',f.value);
  }
  for(const [index,ch] of study.chapters.entries()){
    const dest=byId('blocks-'+index);
    for(const b of ch.blocks||[]){
      const box=el(dest,'article',null,'panel');
      box.id='block-'+b.id;box.dataset.type=b.type;
      link(guide,b.short||b.title,box.id);
      el(box,'div',b.id+'　/　'+({image:'图解',timeline:'逐步回放',matrix:'影响矩阵',compare:'情景对照',lookup:'规则试算'})[b.type],'kicker');
      el(box,'h3',b.title);
      const caption=el(box,'p',b.note);cites(caption,b.refs);
      if(b.type==='image')picture(box,b);
      else ({timeline,matrix,compare:compareRows,lookup:lookupRule})[b.type](box,b,study.tables[b.table].rows);
    }
  }
  if(!guide.children.length)guide.remove();
  else{
    const start=byId('start');
    start.href=guide.firstElementChild.getAttribute('href');start.textContent='看图与交互 ↘';
  }
}
presentBlocks();
