(() => {
  'use strict';
  const id = key => document.getElementById(key);
  const geo=window.DKR_MAP, events=window.DKR_EVENTS;
  const months=['Весь год','Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'];
  const short=['Год','Янв','Фев','Мар','Апр','Май','Июн','Июл','Авг','Сен','Окт','Ноя','Дек'];
  const gen=['','января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
  const sm=['','янв','фев','мар','апр','мая','июн','июл','авг','сен','окт','ноя','дек'];
  const regs={KHA:'Хабаровский край',KOS:'Костромская область',SVE:'Свердловская область',KAM:'Камчатский край',NIZ:'Нижегородская область',TA:'Республика Татарстан',VOR:'Воронежская область',STA:'Ставропольский край',ALT:'Алтайский край',AST:'Астраханская область',MOW:'Московская область',CHE:'Челябинская область',AL:'Республика Алтай',KDA:'Краснодарский край',UD:'Удмуртская Республика',KGD:'Калининградская область',NVS:'Новосибирская область',PER:'Пермский край',AMU:'Амурская область',TOM:'Томская область',OMS:'Омская область',CU:'Чувашская Республика',SAR:'Саратовская область',KEM:'Кемеровская область',LEN:'Ленинградская область'};
  const places=new Map(geo.points.map(p=>[p.name,p])),pos=e=>places.get(e.city);
  const area=e=>e.city==='Чувашия'||e.city==='Одинцовский район';
  const locationName=e=>e.city==='Чувашия'?'Чувашская Республика':(e.city==='Майма'?'Село Майма':e.city==='Северская'?'Станица Северская':e.city==='Кольцово'?'Р. п. Кольцово':e.city)+', '+regs[pos(e).reg];
  const count=n=>n+' '+({one:'турнир',few:'турнира',many:'турниров',other:'турнира'}[new Intl.PluralRules('ru').select(n)]);
  const when=(e,compact=false)=>{
    const m=compact?sm:gen;
    return e.s[1]+(e.s[0]===e.e[0]?'–':' '+m[e.s[0]]+' – ')+e.e[1]+' '+m[e.e[0]];
  };
  const fullDate=a=>a[1]+' '+gen[a[0]];
  const normalize=s=>s.toLocaleLowerCase('ru').replace(/ё/g,'е').replace(/[^а-яa-z0-9]+/g,' ').trim();
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const eventLinks=e=>Array.isArray(e.links)?e.links.filter(l=>l&&typeof l.url==='string'&&/^https?:\/\//i.test(l.url)):[];
  const index=new Map(events.map(e=>[e.id,normalize([e.title,e.city,e.fest,e.loc||'',locationName(e),e.final?'финал':'этап',e.note||'',eventLinks(e).map(l=>l.title||'').join(' ')].join(' '))]));
  const validFor=(e,m)=>!m||e.s[0]<=m&&e.e[0]>=m;
  const icon=n=>'<svg class="icon" aria-hidden="true"><use href="#i-'+n+'"/></svg>';
  const svg=id('map'),land=id('land'),nodes=id('nodes'),lines=id('lines'),regionLayer=id('regions');
  const results=id('results'),modal=id('modal'),contents=id('contents'),query=id('query'),tip=id('tip');
  const html=(tag,cls,txt)=>{const a=document.createElement(tag);if(cls)a.className=cls;if(txt!=null)a.textContent=txt;return a};
  function draw(parent,type,attrs,txt){
    const el=document.createElementNS(svg.namespaceURI,type);
    for(const k in attrs)el.setAttribute(k,attrs[k]);
    if(txt!=null)el.textContent=txt;
    parent.append(el);return el;
  }
  let month=0,zoom=null,active=null,shown=[],filtered=[],W=0,H=0,base=1,scale=1,dx=0,dy=0;
  let pan=null,animation=null,suppress=false;
  const rows=new Map();
  const onPhone=()=>matchMedia('(max-width:740px)').matches;
  for(let [key,d] of Object.entries({shore:geo.outer,borders:geo.inside,grid:geo.grid,water:geo.water}))id(key).setAttribute('d',d);
  const paths=new Map(Object.entries(geo.group).map(([code,d])=>[code,draw(regionLayer,'path',{d,'fill-rule':'evenodd',class:'region'})]));
  const controls=months.map((text,m)=>{
    const b=html('button');b.type='button';
    if(m===0)b.textContent=text;
    else b.append(html('span','long',text),html('span','tiny',short[m]));
    const title=text+', '+count(events.filter(e=>validFor(e,m)).length);
    b.title=title;b.setAttribute('aria-label',title);
    b.onclick=()=>{month=m;query.value='';zoom=null;refresh()};
    id('periods').append(b);return b;
  });
  const seasonSummary=()=>{const n=events.filter(e=>!e.final).length;return n+' этапов и финал в '+new Set(events.map(e=>pos(e).reg)).size+' регионах'};
  id('subtitle').textContent=seasonSummary();
  function hash(){
    const a=new URLSearchParams();
    if(month)a.set('month',month);
    if(active)a.set('event',active.id);
    else{
      if(query.value.trim())a.set('q',query.value.trim());
      if(zoom)a.set('places',shown.map(e=>e.id).join(','));
    }
    const s=a.toString();return s?'#'+s:'';
  }
  function sync(){
    const u=location.href.split('#')[0]+hash();
    if(location.href!==u)try{history.replaceState(null,'',u)}catch{}
  }
  function fromLink(){
    const s=new URLSearchParams(location.hash.slice(1));
    active=null;
    if(modal.open)modal.close();
    const m=Number(s.get('month'));
    month=Number.isInteger(m)&&m>=1&&m<=12?m:0;
    const event=events.find(e=>e.id===Number(s.get('event')));
    if(event&&!validFor(event,month))month=event.s[0];
    query.value=event?'':(s.get('q')||'').slice(0,100);
    zoom=null;
    if(!event&&s.has('places')){
      const nums=s.get('places').split(',').map(Number);
      let cities=events.filter(e=>nums.includes(e.id)&&validFor(e,month)).map(e=>e.city);
      if(cities.length)zoom=new Set(cities);
    }
    refresh(false);
    if(event)detail(event);
  }
  window.addEventListener('hashchange',fromLink);
  id('brand').onclick=e=>{e.preventDefault();month=0;zoom=null;query.value='';refresh()};
  query.oninput=()=>{zoom=null;refresh()};
  id('clear').onclick=()=>{query.value='';zoom=null;refresh();query.focus()};
  function refresh(animated=true){
    hideTip();
    const words=normalize(query.value).split(' ');
    filtered=events.filter(e=>validFor(e,month)&&words.every(w=>index.get(e.id).includes(w)));
    if(zoom&&!filtered.some(e=>zoom.has(e.city)))zoom=null;
    shown=zoom?filtered.filter(e=>zoom.has(e.city)):filtered;
    controls.forEach((b,m)=>b.setAttribute('aria-pressed',String(m===month)));
    const regionSet=new Set(shown.map(e=>pos(e).reg));
    id('period-title').textContent=zoom?(zoom.size===1?[...zoom][0]:regionSet.size===1?regs[[...regionSet][0]]:'Выбор на карте'):query.value?'Результаты':month?months[month]:'Все турниры';
    id('quantity').textContent=shown.length;
    id('clear').hidden=!query.value;
    const activeReg=regionSet;
    paths.forEach((p,c)=>{p.style.display=activeReg.has(c)?'':'none';p.classList.remove('hot')});
    id('mapempty').hidden=!!shown.length;
    id('mapempty').textContent=query.value?'Ничего не найдено':'В этом месяце нет турниров ДКР';
    renderList();
    sync();
    fitView(animated);
  }
  function renderList(){
    results.replaceChildren();rows.clear();
    let last=-1;
    if(!shown.length){
      const empty=html('div','none');
      const p=html('p',null,query.value?'Попробуйте другое название или посмотрите весь сезон.':'В этой версии календаря на '+months[month].toLowerCase()+' этапы не запланированы.');
      const b=html('button','btn secondary','Показать весь год');
      b.onclick=()=>{month=0;query.value='';zoom=null;refresh()};
      empty.append(p,b);results.append(empty);
    }
    for(const e of shown){
      if(!month&&last!==e.s[0]){
        results.append(html('h3','month-heading',months[e.s[0]]));last=e.s[0];
      }else if(month&&e.s[0]!==last&&shown.some(t=>t.s[0]!==month)){
        results.append(html('h3','month-heading',e.s[0]===month?'Начинаются в этом месяце':'С прошлого месяца'));last=e.s[0];
      }
      const b=html('button','event'),same=e.s[0]===e.e[0];
      const day=html('span','day'+(e.final?' final':'')+(same?'':' two'));
      if(same)day.append(html('span','',e.s[1]+'–'+e.e[1]),html('small','',sm[e.s[0]]));
      else day.append(html('span','',e.s[1]+' '+sm[e.s[0]]),html('span','',e.e[1]+' '+sm[e.e[0]]));
      const name=html('span');
      name.append(html('span','city',e.city),html('span','event-name',e.title));
      b.setAttribute('aria-label',e.city+', '+when(e)+', '+e.title);
      b.append(day,name);
      if(eventLinks(e).length){const mark=html('span','event-mark');mark.title='Есть ссылки и положение';mark.setAttribute('aria-hidden','true');mark.innerHTML=icon('link');b.append(mark)}
      b.onclick=()=>detail(e);
      b.onpointerenter=()=>highlight([e.city]);b.onpointerleave=()=>highlight([]);
      b.onfocus=()=>highlight([e.city]);b.onblur=()=>highlight([]);
      rows.set(e.id,b);results.append(b);
    }
    results.scrollTop=0;
  }
  function highlight(sel){
    const names=new Set(sel);
    if(active)names.add(active.city);
    const regs=new Set([...names].map(x=>places.get(x).reg));
    for(const node of nodes.children)node.classList.toggle('hot',node.cities.some(x=>names.has(x)));
    paths.forEach((el,k)=>el.classList.toggle('hot',regs.has(k)));
    shown.forEach(e=>rows.get(e.id)?.classList.toggle('hot',names.has(e.city)));
  }
  function showTip(g){
    if(pan||modal.open)return;
    const one=g.list.length===1;
    let title=one?g.name+' · '+when(g.list[0]):count(g.list.length);
    let subtitle=one?g.list[0].title:g.items.map(p=>p.name).join(', ');
    tip.replaceChildren(html('b','',title),html('span','',subtitle));
    tip.hidden=false;
    const w=tip.offsetWidth,h=tip.offsetHeight;
    tip.style.left=Math.max(6,Math.min(W-w-6,g.x-w/2))+'px';
    tip.style.top=Math.max(5,Math.min(H-h-5,g.y>h+35?g.y-h-24:g.y+24))+'px';
  }
  function hideTip(){tip.hidden=true}
  function inspect(g){
    if(suppress)return;
    hideTip();
    if(g.list.length===1){detail(g.list[0]);return}
    if(g.items.length===1&&zoom?.size===1){
      if(onPhone())id('calendar').scrollIntoView({block:'start',behavior:'smooth'});
      rows.get(g.list[0].id)?.focus({preventScroll:true});return;
    }
    zoom=new Set(g.items.map(p=>p.name));
    refresh();
  }
  function groupsForMap(){
    const dict=new Map();
    for(const e of shown){
      const p=pos(e),x=p.x*scale+dx,y=p.y*scale+dy;
      if(x<0||x>W||y<0||y>H)continue;
      if(!dict.has(e.city))dict.set(e.city,{items:[p],list:[],x,y});
      dict.get(e.city).list.push(e);
    }
    const groups=[...dict.values()];
    const mergeAt=month?(W<500?21:15):(zoom?36:W<500?41:46);
    while(groups.length>1){
      let d=mergeAt,u=-1,v=-1;
      for(let i=0;i<groups.length;i++)for(let j=i+1;j<groups.length;j++){
        const a=groups[i],b=groups[j],r=Math.hypot(a.x-b.x,a.y-b.y);
        if(r<d){d=r;u=i;v=j}
      }
      if(u<0||(zoom&&groups.length===2&&dict.size===2))break;
      const a=groups[u],b=groups[v],n=a.items.length,k=b.items.length;
      a.x=(a.x*n+b.x*k)/(n+k);a.y=(a.y*n+b.y*k)/(n+k);
      a.list.push(...b.list);a.items.push(...b.items);groups.splice(v,1);
    }
    for(const a of groups){
      a.name=a.items.length===1?a.items[0].name:'';
      a.multi=a.list.length>1;
      a.isFinal=a.list.some(e=>e.final);
      a.note=a.list.length===1&&month&&W>560?when(a.list[0],true):'';
      a.nearest=Math.min(100,...groups.filter(b=>b!==a).map(b=>Math.hypot(a.x-b.x,a.y-b.y)));
      a.radius=a.multi?Math.min(a.list.length>6?18:16,a.nearest*.45):Math.min(8,a.nearest*.42);
      a.reach=a.radius+4;
    }
    return groups;
  }
  const dist=(x,y,r)=>Math.hypot(Math.max(r.l-x,0,x-r.r),Math.max(r.t-y,0,y-r.b));
  const overlaps=(a,b,pad)=>!(a.r+pad<b.l||b.r+pad<a.l||a.b+pad<b.t||b.b+pad<a.t);
  const cross=(a,b,c)=>(b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);
  const intersects=(a,b,c,d)=>cross(a,b,c)*cross(a,b,d)<0&&cross(c,d,a)*cross(c,d,b)<0;
  function placeLabels(groups){
    const sample=draw(nodes,'text',{class:'text-small dkr-label',visibility:'hidden'},'Омск');
    const fs=Math.max(11,parseFloat(getComputedStyle(sample).fontSize)), line=Math.ceil(fs*1.35);
    const boxes=blocked(),links=[];
    for(let a of groups){
      if(!a.name)continue;
      let name=a.name;
      
      let names=[name];
      if(a.name==='Петропавловск-Камчатский'&&W<720)names=['Петропавловск-','Камчатский'];
      else if(W<465&&a.name.includes(' '))names=a.name.split(' ');
      a.text=names;
      a.width=Math.max(...names.concat(a.note).map(t=>{sample.textContent=t;return Math.ceil(sample.getComputedTextLength())}))+4;
      a.height=(names.length+(a.note?1:0))*line+1;
      a.line=line;
      a.density=groups.filter(b=>a!==b&&Math.hypot(a.x-b.x,a.y-b.y)<60).length;
    }
    sample.remove();
    const targets=groups.filter(a=>a.name).sort((a,b)=>b.density-a.density||b.width-a.width);
    const bounds={l:8,t:8,r:W-8,b:H-8};
    for(let a of targets){
      let best,score=Infinity, w=a.width,h=a.height;
      const maxDist=(!month&&!zoom)?64:W<460?125:105;
      const gap=a.reach+3;
      let place=(l,t,priority)=>{
        let r={l,t,r:l+w,b:t+h};
        if(l<bounds.l||t<bounds.t||r.r>bounds.r||r.b>bounds.b||boxes.some(s=>overlaps(r,s,4)))return;
        const x=Math.min(r.r,Math.max(l,a.x)), y=Math.min(r.b,Math.max(t,a.y));
        const len=Math.hypot(x-a.x,y-a.y);
        if(len<gap-0.1||len>maxDist)return;
        const end={x,y};
        const middle=Math.hypot(a.x-l-w/2,a.y-t-h/2);
        let val=len+priority+.12*middle;
        if(val>=score)return;
        for(let b of groups){
          if(b===a)continue;
          if(dist(b.x,b.y,r)<b.reach+2)return;
          const t=Math.max(0,Math.min(1,((b.x-a.x)*(x-a.x)+(b.y-a.y)*(y-a.y))/(len*len)));
          if(Math.hypot(a.x+(x-a.x)*t-b.x,a.y+(y-a.y)*t-b.y)<b.reach)val+=130;
        }
        for(let [u,v] of links)if(intersects(a,end,u,v))val+=160;
        for(let fraction=.12;fraction<1;fraction+=.1){
          let qx=a.x+(end.x-a.x)*fraction,qy=a.y+(end.y-a.y)*fraction;
          if(boxes.some(b=>dist(qx,qy,b)<1.9))val+=130;
          for(let [u,v] of links)if(dist(u.x+(v.x-u.x)*fraction,u.y+(v.y-u.y)*fraction,r)<1.9)val+=100;
        }
        if(val<score){score=val;best={...r,end,len}}
      };
      for(let step=0;step<maxDist;step+=5){
        if(step+gap>score+1)break;
        let g=gap+step;
        for(let k of [0,-.5,.5,-1,1,-1.7,1.7,-2.5,2.5,-3.5,3.5]){
          let t=a.y-h/2+k*line;
          place(a.x+g,t,Math.abs(k)*2);
          place(a.x-w-g,t,1+Math.abs(k)*2);
        }
        for(let k of [0,-.2,.2,-.4,.4,-.5,.5,-.65,.65]){
          let l=Math.min(Math.max(4,a.x-w/2+k*w),W-w-4);
          place(l,a.y-g-h,3+Math.abs(k)*4);
          place(l,a.y+g,4+Math.abs(k)*4);
        }
      }
      if(best){
        a.box=best;boxes.push(best);links.push([a,best.end]);
      }
    }
  }
  function blocked(){
    const viewport=svg.getBoundingClientRect();
    return ['compass','map-actions','all'].map(id).filter(e=>!e.hidden).map(e=>{
      const r=e.getBoundingClientRect();
      return {l:r.left-viewport.left,t:r.top-viewport.top,r:r.right-viewport.left,b:r.bottom-viewport.top};
    });
  }
  function markers(){
    nodes.replaceChildren();lines.replaceChildren();
    const groups=groupsForMap();
    placeLabels(groups);
    for(const a of groups){
      const {x,y,radius:r,box:b}=a;
      if(b&&(a.nearest<30||b.len>a.reach+7||groups.some(k=>k!==a&&dist(k.x,k.y,b)<b.len+5))){
        draw(lines,'path',{d:'M'+x+','+y+'L'+b.end.x+','+b.end.y});
      }
      const title=a.list.length===1?a.name+', '+when(a.list[0])+', '+a.list[0].title:count(a.list.length)+'. '+a.items.map(p=>p.name).join(', ');
      const g=draw(nodes,'g',{class:'mark'+(a.multi?' cluster':'')+(a.isFinal?' final':''),role:'button',tabindex:'0','aria-label':title});
      g.cities=a.items.map(p=>p.name);
      g.onclick=()=>inspect(a);
      g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();inspect(a)}};
      g.onpointerenter=e=>{if(e.pointerType==='mouse'&&!pan){highlight(g.cities);showTip(a)}};
      g.onpointerleave=()=>{hideTip();highlight([])};
      g.onfocus=()=>{if(g.matches(':focus-visible')){showTip(a);highlight(g.cities)}};
      g.onblur=g.onpointerleave;
      draw(g,'circle',{class:'halo',cx:x,cy:y,r:Math.min(r+4,a.nearest*.54)});
      if(!a.multi&&area(a.list[0])){
        draw(g,'rect',{class:'pin',x:x-r*.93,y:y-r*.93,width:1.86*r,height:1.86*r,rx:1.8,transform:'rotate(45 '+x+' '+y+')'});
      }else draw(g,'circle',{class:'pin',cx:x,cy:y,r});
      if(a.multi)draw(g,'text',{class:'number',x,y,'text-anchor':'middle','dominant-baseline':'central'},a.list.length);
      else if(a.list[0].s[0]<month)draw(g,'circle',{fill:'white',cx:x,cy:y,r:r*.39});
      if(b){
        const left=b.l>=x,right=b.r<=x,anchor=left?'start':right?'end':'middle';
        const tx=left?b.l+2:right?b.r-2:(b.l+b.r)/2;
        const words=a.text.concat(a.note?[a.note]:[]);
        words.forEach((t,i)=>draw(g,'text',{class:'dkr-label'+(i>=a.text.length?' date-line':''),x:tx,y:b.t+(i+.5)*a.line,'text-anchor':anchor,'dominant-baseline':'central'},t));
        draw(g,'rect',{class:'target',x:b.l,y:b.t,width:a.width,height:a.height});
      }
      draw(g,'circle',{class:'target',cx:x,cy:y,r:Math.min(a.nearest/2,22)});
    }
    highlight([]);
  }
  function applyTransform(){
    land.setAttribute('transform','translate('+dx+' '+dy+') scale('+scale+')');
    svg.classList.toggle('zoomed',scale>base*1.001);
    id('plus').disabled=scale>Math.max(base*23.9,17.99);id('minus').disabled=scale<base*1.001;
    id('all').hidden=!zoom&&scale<=base*1.001;
  }
  function go(x,y,k,animated=true){
    cancelAnimationFrame(animation);hideTip();
    const initial=[dx,dy,scale];
    function end(){dx=x;dy=y;scale=k;applyTransform();markers()}
    if(!animated||Math.abs(k-scale)<.01||matchMedia('(prefers-reduced-motion: reduce)').matches){end();return}
    nodes.replaceChildren();lines.replaceChildren();
    const start=performance.now();
    const move=t=>{
      let p=Math.max(0,Math.min(1,(t-start)/250)),f=1-(1-p)**3;
      dx=initial[0]+(x-initial[0])*f;dy=initial[1]+(y-initial[1])*f;scale=initial[2]+(k-initial[2])*f;
      applyTransform();
      if(p<1)animation=requestAnimationFrame(move);else end();
    };
    animation=requestAnimationFrame(move);
  }
  function fitView(animated=true){
    W=svg.clientWidth;H=svg.clientHeight;
    if(W<24||H<24)return;
    svg.setAttribute('viewBox','0 0 '+W+' '+H);
    const margin=W<500?14:W<800?28:43;
    base=Math.min((W-2*margin)/geo.w,(H-36)/geo.h);
    let k=base,cx=geo.w/2,cy=geo.h/2,mid=H/2-(onPhone()?6:0);
    if(zoom&&shown.length){
      const xx=shown.map(e=>pos(e).x),yy=shown.map(e=>pos(e).y);
      const x0=Math.min(...xx),x1=Math.max(...xx),y0=Math.min(...yy),y1=Math.max(...yy);
      cx=(x0+x1)/2;cy=(y0+y1)/2;
      k=Math.max(k,Math.min(Math.max(15,base*15),(W-140)/Math.max(x1-x0,6),(H-152)/Math.max(y1-y0,6)));
      if(zoom.size===1)k=base*4;
    }
    go(W/2-cx*k,mid-cy*k,k,animated);
  }
  function resetView(){zoom=null;refresh()}
  id('fit').onclick=id('all').onclick=resetView;
  function adjust(factor){
    const k=Math.max(base,Math.min(Math.max(base*24,18),scale*factor));
    if(k<=base*1.001){resetView();return}
    go(W/2+(dx-W/2)*k/scale,H/2+(dy-H/2)*k/scale,k);
  }
  id('plus').onclick=()=>adjust(1.65);
  id('minus').onclick=()=>adjust(1/1.65);
  svg.onpointerdown=e=>{
    if(scale<=base*1.001||e.button!==0||!e.isPrimary)return;
    pan={x:e.clientX,y:e.clientY,dx,dy,pid:e.pointerId};
  };
  svg.onpointermove=e=>{
    if(!pan||pan.pid!==e.pointerId)return;
    let u=e.clientX-pan.x,v=e.clientY-pan.y;
    if(!suppress&&Math.hypot(u,v)<5)return;
    if(!suppress){
      suppress=true;cancelAnimationFrame(animation);hideTip();svg.setPointerCapture(e.pointerId);svg.classList.add('moving');
    }
    dx=Math.min(W*.78,Math.max(W*.22-geo.w*scale,pan.dx+u));
    dy=Math.min(H*.78,Math.max(H*.22-geo.h*scale,pan.dy+v));
    applyTransform();
    const trans='translate('+(dx-pan.dx)+' '+(dy-pan.dy)+')';
    nodes.setAttribute('transform',trans);lines.setAttribute('transform',trans);
  };
  function endPan(){
    if(!pan)return;
    pan=null;
    if(suppress){
      svg.classList.remove('moving');
      nodes.removeAttribute('transform');lines.removeAttribute('transform');
      markers();setTimeout(()=>suppress=false,30);
    }
  }
  svg.onpointerup=svg.onpointercancel=svg.onlostpointercapture=endPan;
  svg.onpointerleave=()=>{if(!suppress)pan=null};
  new ResizeObserver(()=>{if(W!==svg.clientWidth||H!==svg.clientHeight)fitView(false)}).observe(svg);
  function dialog(body){
    contents.innerHTML=body;
    if(!modal.open)modal.showModal();
    modal.scrollTop=0;id('close').focus({preventScroll:true});
  }
  id('close').onclick=()=>modal.close();
  modal.addEventListener('close',()=>{
    if(modal.open)return;
    active=null;sync();hideTip();highlight([]);
  });
  modal.addEventListener('click',e=>{
    if(e.target!==modal)return;
    const r=modal.getBoundingClientRect();
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)modal.close();
  });
  function detail(e){
    active=e;sync();hideTip();highlight([e.city]);
    const note=area(e)?'<p>В календаре указан только '+(e.city==='Чувашия'?'регион':'район')+'. Положение метки приблизительное.</p>':'';
    const links=eventLinks(e);
    const linksHtml=links.length?'<div class="detail-links"><div class="detail-links-title">Информация о турнире</div>'+
      links.map(l=>'<a class="detail-link" href="'+esc(l.url)+'" target="_blank" rel="noopener noreferrer">'+icon('link')+'<span>'+esc(l.title||l.url)+'</span></a>').join('')+'</div>':'';
    dialog('<div class="eyebrow">'+(e.final?'Финал':'Этап')+' ДКР 2027</div>'+
      '<h2 id="modalHeading">'+e.title+'</h2><div class="info-line">'+icon('marker')+locationName(e)+'</div>'+
      '<div class="detail-dates"><div><span>Приезд</span><b>'+fullDate(e.s)+'</b></div><div><span>Отъезд</span><b>'+fullDate(e.e)+'</b></div></div>'+
      (e.fest?'<p>Этап Всероссийского шахматного фестиваля «'+e.fest+'».</p>':'')+note+linksHtml+
      '<p class="footnote">№ '+e.id+' в календаре ФШР, лист «Дети»'+(e.note?' · '+e.note:'')+'</p>'+
      '<div class="dialog-actions"><a class="btn primary" id="ics">'+icon('calendar')+'В календарь</a><button class="btn secondary" id="eventlink">'+icon('share')+'Поделиться</button></div>');
    const link=id('ics');link.download='DKR-2027-'+e.id+'.ics';link.href='data:text/calendar;charset=utf-8,'+encodeURIComponent(calendarFile(e));
    id('eventlink').onclick=sharing;
  }
  function calendarFile(e){
    const fmt=(a,plus=0)=>new Date(Date.UTC(2027,a[0]-1,a[1]+plus)).toISOString().slice(0,10).replace(/-/g,'');
    const escapeICS=s=>s.replace(/[\\,;]/g,v=>'\\'+v).replace(/\r?\n/g,'\\n');
    const fold=s=>{
      let n=0,r='';
      for(const c of s){const b=new TextEncoder().encode(c).length;if(n+b>73){r+='\r\n ';n=1}n+=b;r+=c}
      return r;
    };
    const body=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Chess Atlas//DKR 2027//RU','CALSCALE:GREGORIAN','BEGIN:VEVENT','UID:dkr-2027-'+e.id+'@chess-atlas.invalid','DTSTAMP:'+new Date().toISOString().slice(0,19).replace(/[-:]/g,'')+'Z','DTSTART;VALUE=DATE:'+fmt(e.s),'DTEND;VALUE=DATE:'+fmt(e.e,1),'SUMMARY:'+escapeICS('ДКР · '+e.title),'LOCATION:'+escapeICS(locationName(e)),'DESCRIPTION:'+escapeICS('Даты включают приезд и отъезд. '+(area(e)?'Место проведения уточняется. ':'')+'Календарь ФШР 2027, версия 4.'),'END:VEVENT','END:VCALENDAR',''].map(fold).join('\r\n');
    return body;
  }
  function sharing(){
    const event=active;
    if(location.protocol==='file:'){
      dialog('<h2 id="modalHeading">Ссылка на карту</h2><p>Открыта локальная копия. После размещения на хостинге кнопка будет использовать адрес сайта.</p>');return;
    }
    const url=location.href.split('#')[0]+hash();
    const label=event?event.city+' · '+when(event)+'. '+event.title:(month||zoom||query.value)?months[month]+' · '+count(shown.length):seasonSummary();
    dialog('<h2 id="modalHeading">Поделиться '+(event?'турниром':'картой')+'</h2><p id="link-description"></p><input class="linkbox" aria-label="Ссылка" id="url" readonly><div class="dialog-actions"><button class="btn primary" id="copy">'+icon('copy')+'Скопировать ссылку</button>'+(navigator.share?'<button class="btn secondary" id="send">'+icon('share')+'Поделиться</button>':'')+'</div><p id="copied" role="status" hidden></p>');
    id('link-description').textContent=label;
    const field=id('url');field.value=url;field.onclick=()=>field.select();
    id('copy').onclick=async()=>{
      let copied=false;
      try{await navigator.clipboard.writeText(url);copied=true}catch{field.focus();field.select();try{copied=document.execCommand('copy')}catch{}}
      if(id('copied')){id('copied').hidden=false;id('copied').textContent=copied?'Ссылка скопирована':'Выделите ссылку и скопируйте её вручную.'}
    };
    if(id('send'))id('send').onclick=async()=>{
      try{await navigator.share({title:document.title,text:'Детский Кубок России по шахматам. '+label,url})}
      catch(e){if(e.name!=='AbortError'&&id('copied')){id('copied').hidden=false;id('copied').textContent='Скопируйте ссылку с помощью кнопки.'}}
    };
    if(event){
      const b=html('button','btn quiet','Вернуться к турниру');
      b.onclick=()=>detail(event);contents.append(b);
    }
  }
  id('share').onclick=sharing;
  id('source').onclick=id('about').onclick=()=>{
    dialog('<h2 id="modalHeading">О календаре</h2>'+
      '<p>Здесь собраны все турниры с пометкой «ДКР» на листе «Дети» в четвёртой версии календаря Федерации шахмат России на 2027 год.</p>'+
      '<p>Если турнир проходит на стыке месяцев, он виден в обоих. В общем списке его учитываем один раз, по дню приезда. Пустая середина метки означает, что турнир начался в предыдущем месяце.</p>'+
      '<p>Число на метке показывает, сколько турниров находится рядом. В оранжевой группе есть финал. Нажмите на группу, чтобы увидеть места проведения.</p>'+
      '<p>Для «Подмосковной весны» указан Одинцовский район, для «Шоколадного кубка» — Чувашская Республика. Ромбами отмечены примерные места проведения.</p>'+
      '<p>В карточках этапов собраны ссылки на сайты турниров, положения и другие материалы организаторов, если они уже опубликованы. Значок ссылки в списке показывает, что в карточке турнира есть дополнительные материалы.</p>'+
      '<p>Сайт независимый. Данные не обновляются автоматически. Перед поездкой проверьте положение турнира на <a href="https://ruchess.ru/" target="_blank" rel="noopener noreferrer">сайте ФШР</a> или у организаторов.</p>'+
      '<p class="footnote">Географическая основа — <a href="https://www.naturalearthdata.com/" target="_blank" rel="noopener noreferrer">Natural Earth</a>. Координаты населённых пунктов предоставлены <a href="https://www.geonames.org/" target="_blank" rel="noopener noreferrer">GeoNames</a> по лицензии <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>. Для отображения данные спроецированы и упрощены.</p>');
  };
  fromLink();
  document.fonts.ready.then(()=>fitView(false));
})();
