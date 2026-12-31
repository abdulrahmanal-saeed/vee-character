'use strict';
const catalog=window.VEE_WARDROBE;
const SLOT_LABEL={head:'القبعة',face:'النظارة',body:'اللبس',charm:'الإكسسوار'};
const THEMES={lavender:'#614FAF',mint:'#08786F',pink:'#A53D66',blue:'#315BB0',copper:'#9B531B'};
const LOOKS={work:{head:'street-cap',face:'round-specs',body:'little-blazer',charm:'star-pin'},night:{head:'night-beanie',face:null,body:'mint-scarf',charm:'moon-pin'},party:{head:'little-crown',face:'heart-specs',body:'evening-bow',charm:'rose-pin'}};
const $=id=>document.getElementById(id);
const byId=id=>catalog.find(x=>x.id===id);
let selection={head:null,face:null,body:null,charm:null},theme='lavender',lookName='Vee الأساسية',saved=[],baseContent='',revision=0,currentRender=null;
const parser=new DOMParser();
function cleanState(x){return Object.fromEntries(Object.keys(SLOT_LABEL).map(slot=>[slot,byId(x?.[slot])?.slot===slot?x[slot]:null]));}
function safeStore(key,value){try{localStorage.setItem(key,JSON.stringify(value));return true;}catch{return false;}}
function loadStorage(){try{const raw=JSON.parse(localStorage.getItem('veeWardrobe:v1')||'{}'); selection=cleanState(raw.selection);theme=Object.hasOwn(THEMES,raw.theme)?raw.theme:'lavender';lookName=typeof raw.lookName==='string'?raw.lookName:'Vee الأساسية';saved=(Array.isArray(raw.saved)?raw.saved:[]).slice(0,10).map((x,i)=>({id:String(x.id||i),name:String(x.name||'لوك'),selection:cleanState(x.selection),theme:Object.hasOwn(THEMES,x.theme)?x.theme:'lavender'}));}catch{saved=[];}}
function persist(){return safeStore('veeWardrobe:v1',{selection,theme,lookName,saved});}
function notice(t){$('notice').textContent=t;}
function drawCatalog(){for(const item of catalog){const b=document.createElement('button');b.type='button';b.className='piece';b.dataset.item=item.id;b.draggable=true;b.setAttribute('aria-label',item.name);b.setAttribute('aria-pressed','false');b.title=item.en;b.innerHTML='<svg viewBox="'+item.box+'" aria-hidden="true">'+item.svg+'</svg><span class="label">'+item.name+'</span>';b.onclick=()=>wear(item.id);b.ondragstart=e=>{e.dataTransfer.setData('text/plain',item.id);e.dataTransfer.effectAllowed='copy';};$(item.slot+'-pieces').append(b);}}
function wear(id){const item=byId(id);if(!item)return;selection[item.slot]=selection[item.slot]===id?null:id;lookName='لوك مخصص';notice(selection[item.slot]?('تم ارتداء '+item.name):('تم خلع '+item.name));render();}
const baseCache={};
async function loadBase(t){
 if(!baseCache[t]){
   const data=await fetch('../assets/themes/'+t+'.svg');if(!data.ok)throw Error('Base art unavailable');
   const doc=parser.parseFromString(await data.text(),'image/svg+xml');if(doc.querySelector('parsererror'))throw Error('SVG is invalid');
   baseCache[t]=doc.documentElement.innerHTML;
 }
 return baseCache[t];
}
async function redraw(){
 const epoch=++revision; const currentTheme=theme; const layers={...selection};
 try{
 const base=await loadBase(currentTheme);if(epoch!==revision)return;
 $('vee-art').innerHTML=base;
 // Preserve front orbit over the clothing, but keep all categories individually addressable.
 const rig=$('vee-art').querySelector('#vee-rig'),front=rig?.querySelector('#orbit-front');
 for(const slot of ['body','head','face','charm']){
  const item=byId(layers[slot]);if(!item)continue;
  const g=document.createElementNS('http://www.w3.org/2000/svg','g');g.id='wardrobe-'+slot;g.dataset.item=item.id;g.innerHTML=item.svg;
  if(front&&slot==='body')rig.insertBefore(g,front);else rig.append(g);
 }
 baseContent=base;
 $('download-svg').disabled=false;
 }catch(e){if(epoch===revision){notice('تعذّر تحميل أصل Vee. افتح المعاينة من GitHub Pages.');$('download-svg').disabled=true;}}
}
function render(){
 document.querySelectorAll('[data-item]').forEach(b=>{if(b.matches('button'))b.setAttribute('aria-pressed',String(selection[byId(b.dataset.item).slot]===b.dataset.item));});
 document.querySelectorAll('[data-theme]').forEach(b=>b.setAttribute('aria-pressed',String(theme===b.dataset.theme)));
 $('slots').replaceChildren();
 for(const [slot,label] of Object.entries(SLOT_LABEL)){const item=byId(selection[slot]),b=document.createElement('button');b.className='slot'+(item?' active':'');b.type='button';b.innerHTML='<span>'+label+'</span><b>'+(item?item.name+' ×':'فارغ')+'</b>';b.disabled=!item;b.onclick=()=>wear(item.id);$('slots').append(b);}
 const n=Object.values(selection).filter(Boolean).length;
 $('selection-count').textContent=n? n+' من 4 قطع':'بدون إكسسوارات';$('look-name').textContent=n?lookName:'Vee الأساسية';
 persist();currentRender=redraw();drawSaved();
}
function drawSaved(){const list=$('saved-list');list.replaceChildren();if(!saved.length){const e=document.createElement('span');e.className='empty';e.textContent='احفظ أول لوك ليظهر هنا.';list.append(e);return;}
 for(const entry of saved){const b=document.createElement('button');b.type='button';b.textContent=entry.name;b.setAttribute('aria-label','استرجاع '+entry.name);b.onclick=()=>{selection=cleanState(entry.selection);theme=entry.theme;lookName=entry.name;notice('تم استرجاع اللوك');render();};const del=document.createElement('button');del.type='button';del.dataset.delete=entry.id;del.textContent='×';del.setAttribute('aria-label','حذف '+entry.name);del.onclick=()=>{saved=saved.filter(x=>x.id!==entry.id);persist();drawSaved();notice('تم حذف اللوك المحفوظ');};const wrap=document.createElement('span');wrap.append(b,del);list.append(wrap);}}
Object.entries(THEMES).forEach(([id,color])=>{const b=document.createElement('button');b.type='button';b.className='theme';b.dataset.theme=id;b.style.background=color;b.setAttribute('aria-label','لون '+id);b.onclick=()=>{theme=id;render();};$('themes').append(b);});
$('doors-btn').onclick=()=>{const isOpen=$('doors-btn').getAttribute('aria-expanded')==='true';$('cabinet').classList.toggle('closed',isOpen);$('interior').inert=isOpen;$('doors-btn').setAttribute('aria-expanded',String(!isOpen));$('doors-btn').innerHTML=isOpen?'فتح الدولاب <span>⌄</span>':'إقفال الدولاب <span>⌄</span>';};
$('drawer-btn').onclick=()=>{const open=$('drawer-btn').getAttribute('aria-expanded')==='true';$('drawer-tray').classList.toggle('closed',open);$('drawer-tray').inert=open;$('drawer-btn').setAttribute('aria-expanded',String(!open));};
for(const b of document.querySelectorAll('[data-look]'))b.onclick=()=>{const type=b.dataset.look;if(type==='random'){for(const slot of Object.keys(SLOT_LABEL)){const options=catalog.filter(x=>x.slot===slot);selection[slot]=options[Math.floor(Math.random()*options.length)].id;}lookName='لوك مفاجأة';}else {selection={...LOOKS[type]};lookName={work:'لوك الشغل',night:'لوك النوم',party:'لوك المناسبة'}[type];}notice('تم اختيار '+lookName);render();};
$('reset').onclick=()=>{selection=cleanState(null);lookName='Vee الأساسية';notice('تم خلع كل القطع');render();};
$('save-look').onclick=()=>{if(!Object.values(selection).some(Boolean)){notice('اختار قطعة على الأقل الأول.');return;}const existing=saved.find(x=>x.theme===theme&&JSON.stringify(x.selection)===JSON.stringify(selection));if(existing){notice('اللوك محفوظ بالفعل.');return;}if(saved.length>=10){notice('الدولاب فيه 10 لوكات محفوظة. احذف واحد الأول.');return;}const name=lookName==='لوك مخصص'?'لوك '+(saved.length+1):lookName;saved.push({id:Date.now()+'-'+saved.length,name,theme,selection:{...selection}});lookName=name;render();notice(persist()?'اتحفظ '+name+' على الجهاز ده.':'حفظ مؤقت؛ التخزين المحلي غير متاح.');};
$('download-svg').onclick=async()=>{await currentRender;if(!baseContent)return;const clone=$('vee-art').cloneNode(true);clone.setAttribute('viewBox','0 0 640 360');clone.setAttribute('width','640');clone.setAttribute('height','360');clone.setAttribute('xmlns','http://www.w3.org/2000/svg');clone.id='vee-outfit';const blob=new Blob([new XMLSerializer().serializeToString(clone)],{type:'image/svg+xml;charset=utf-8'});const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='vee-outfit.svg';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notice('تم تجهيز SVG بخلفية شفافة.');};
const zone=$('dress-zone');zone.ondragover=e=>{e.preventDefault();zone.classList.add('drag-over');};zone.ondragleave=()=>zone.classList.remove('drag-over');zone.ondrop=e=>{e.preventDefault();zone.classList.remove('drag-over');const item=byId(e.dataTransfer.getData('text/plain'));if(item){selection[item.slot]=item.id;lookName='لوك مخصص';notice('تم ارتداء '+item.name);render();}};
loadStorage();drawCatalog();$('item-count').textContent=catalog.length;render();
