// Offline visual prototype. No storage, RPC, external fonts, or account access.
const $=s=>document.querySelector(s), root=document.documentElement
const paths={
 home:'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z',
 target:'M21 12a9 9 0 1 1-9-9M17 12a5 5 0 1 1-5-5M12 12l7-7m-2-2v4h4',
 account:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2q0-5 8-5t8 5v2Z',
 window:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M3 9h18M6 6.5h.2m3 0h.2',
 exam:'M7 3h10q2 0 2 2v14q0 2-2 2H7q-2 0-2-2V5q0-2 2-2M9 9h6m-6 5 2 2 4-4',
 palette:'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M12 3v18M15 6v12m3-10v8',
 refresh:'M20 10a8 8 0 1 0-1 7M20 4v6h-6',
 logs:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M7 9l3 3-3 3m6 0h4',
 moon:'M21 14A9 9 0 0 1 10 3a9.2 9.2 0 1 0 11 11Z',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
 group:'M12 8a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M2 20q0-6 6.5-6t6.5 6ZM15 5q6 2 1 6m1 3q5 1 5 6h-4',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
 check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
 adjust:'M3 7h5m4 0h9M3 17h11m4 0h3M12 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 stop:'M7 5h10q2 0 2 2v10q0 2-2 2H7q-2 0-2-2V7q0-2 2-2',play:'M6 4L20 12 6 20Z',close:'M6 6l12 12M6 18 18 6'
}
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="'+(['stop','play'].includes(k)?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>'
const pages=['学习概览','学习设置','账号与登录','运行与浏览器','考试答题','外观与更新']
const params=new URLSearchParams(location.search)
let draftManual=false
let page=Number(params.get('page'))||0, night=params.has('night'), manual=false, mode=params.get('state')||'running', read=false, toastTimer
const classes=['人工智能与未来学习','数据可视化设计基础','大语言模型的应用实践','数字时代的创新思维']
const running=()=>mode==='running'
const bar=p=>'<div class="line"><div class="track"><i style="transform:scaleX('+p/100+')"></i></div><span>'+p+'%</span></div>'
const ring=(p,color)=>`<svg class="ring" viewBox="0 0 60 60" fill="none" stroke-width="5"><circle cx="30" cy="30" r="26" stroke="var(--edge)"/><circle cx="30" cy="30" r="26" stroke="var(--${color})" pathLength="100" stroke-dasharray="${p} 100" stroke-linecap="round" transform="rotate(-90 30 30)"/></svg>`
const spark='<svg class="spark" viewBox="0 0 88 44" preserveAspectRatio="none"><defs><linearGradient id="f" x2="0" y2="1"><stop stop-color="var(--sea)" stop-opacity=".36"/><stop offset="1" stop-color="var(--sea)" stop-opacity="0"/></linearGradient></defs><path d="M2 37L16 33L30 32L42 21L58 20L70 13L83 6V44H2Z" fill="url(#f)"/><path d="M2 37L16 33L30 32L42 21L58 20L70 13L83 6" fill="none" stroke="var(--sea)" stroke-width="2"/><circle cx="83" cy="6" r="3" fill="var(--teal)"/></svg>'
function metric(name,key,val,sub,graphic){
 return `<div class="metric"><label>${icon(key)}${name}</label><strong>${val}<small>学时</small></strong><small>${sub}</small>${graphic}</div>`
}
function dashboard(){
 const active=running(), done=mode==='completed', idle=mode==='ready', failed=mode==='failed', stopped=mode==='stopped'
 const status=active?'正在学习':done?'任务已结束':idle?'等待开始':failed?'同步失败':stopped?'已停止':'正在安全停止'
 const title=active?classes[0]:done?'本次目标已达成':idle?'准备开始学习':failed?'暂时无法同步学时':stopped?'学习进度已保留':'正在保存进度…'
 const meter='<span class="bars"><i></i><i></i><i></i><i></i></span>'
 const info=active?'当前课程 · 预计还需 12 分钟':idle?'开始学习后，这里会显示当前课程。':done?'本次获得 4 学时':failed?'请检查网络连接，再同步学时。':stopped?'继续学习时会检查可用断点。':'正在等待当前步骤结束。'
 const list=classes.map((t,i)=>{
  const p=done?100:[68,42,86,100][i]
  return `<div class="task ${p===100?'done':''}" style="--accent:var(--${['teal','blue','teal','good'][i]})"><div class="type">${icon(['play','book','play','check'][i])}</div><button data-focus="${i}" class="name" ${active&&p<100?'':'disabled style="opacity:1"'}><small>0${i+1}　</small>${t}</button>${bar(p)}<time>${p<100 && active?'剩 '+[12,26,5][i]+' 分钟':'—'}</time><span class="state">${p===100?icon('check')+'已完成':active?'学习中':status}</span></div>`
 }).join('')
 const known=!idle&&!failed
 $('#content').innerHTML=`<div class="hero ${active?'':'idle'}">
  <div class="scene"><canvas class="field" aria-hidden="true"></canvas></div>
  <div class="copy">
   <div class="badge">${active?meter:icon(done?'check':'clock')}${status}　·　${manual?'手动链接':'自动学习　 ·　 集中培训'}</div>
   <h1 title="${title}">${title}</h1>${active?bar(68):''}
   <div class="hint">${info}</div>
   <div class="actions"><button class="${active?'glass':'primary'}" id="run" ${mode==='stopping'?'disabled':''}>${icon(active?'stop':failed?'refresh':'play')}${active?'停止学习':failed?'重新同步':stopped?'继续学习':mode==='stopping'?'正在停止':'开始学习'}</button><button class="glass" data-page="1">${icon('adjust')}学习设置</button></div>
  </div></div>
  <div class="summary">
   ${metric('集中培训','group',known?(done?'24':'22.5'):'—',known?(done?'目标 24 · 已达成':'目标 24 · 还需 1.5'):'待同步',known?ring(done?100:93.75,'sea'):'')}
   ${metric('网络自学','book',known?'16':'—',known?'应训 28 · 还需 12':'待同步',known?ring(57.14,'blue'):'')}
   ${metric('本次已学','clock',known?(done?'4':'2.5'):'—',known?(manual?'已处理 1 / 4 个链接':done?'本次目标已达成':'本次目标 62.5%'):'尚未开始',known?spark:'')}
  </div>
  <div class="work"><div class="row"><h2>学习线程 <small>${known?'4':'0'}</small></h2><small>${known?'已运行 01:18:32　 ·　 学时同步于 15:26':'尚未同步'}</small></div>
  ${known?'<div style="margin-top:9px">'+list+'</div>':'<p class="hint">有任务后会在这里显示每个线程的进度。</p>'}</div>`
}
function logs(show){
 if(show){read=true;$('#journal').classList.remove('unread')}
 $('#logs').hidden=!show
 if(!show)return
 const entries=[
  ['14:08:02','信息','学习引擎已连接'],['14:08:07','成功','已登录学习平台'],['14:08:10','信息','学时已同步'],
  ['14:08:11','信息','集中培训目标为 24 学时'],['14:08:15','信息','已启动 4 个学习线程'],
  ['15:21:32','警告','已跳过重复链接，继续学习下一门课程'],['15:22:42','成功','数字时代的创新思维 · 课程已完成'],
  ['15:26:34','信息','本次已获得 2.5 学时']
 ]
 $('#logs').innerHTML='<div class="row"><h2>'+icon('logs')+'运行日志 <small id="total"></small></h2><input type="search" placeholder="搜索日志" aria-label="搜索日志" class="end"><select aria-label="日志级别"><option>全部</option><option>信息</option><option>成功</option><option>警告</option><option>错误</option></select><button class="icon glass" data-do="copy" title="复制当前日志">'+icon('exam')+'</button><button class="icon glass" data-do="expand" title="展开或还原">⤢</button><button class="icon glass" data-do="close" aria-label="关闭日志">'+icon('close')+'</button></div><div id="entries"></div>'
 const filter=()=>{
  const term=$('#logs input').value,kind=$('#logs select').value
  const visible=entries.filter(([,tag,text])=>text.includes(term)&&(kind==='全部'||tag===kind))
  $('#total').textContent=visible.length
  $('#entries').innerHTML=visible.map(([time,tag,text])=>'<p><time>'+time+'</time><strong style="color:var(--'+({'信息':'blue','成功':'teal','警告':'alert'}[tag])+')">'+tag+'</strong>'+text+'</p>').join('')||'<p>没有匹配的日志</p>'
  $('#entries').scrollTop=$('#entries').scrollHeight
 }
 $('#logs input').oninput=filter;$('#logs select').onchange=filter;filter()
}
function theme(){
 root.classList.toggle('night',night)
 $('#theme').innerHTML=icon(night?'sun':'moon')
 Flux.mount($('.field'),night,mode)
}
function render(){
 $('nav').innerHTML=pages.map((name,i)=>(i===0?'<label>学习</label>':i===2?'<label>应用</label>':'')+`<button data-page="${i}" ${page===i?'class="current" aria-current="page"':''}>${icon(Object.keys(paths)[i])}${name}</button>`).join('')
 $('#page').textContent=pages[page]
 $('#sync').innerHTML=icon('refresh')
 $('#sync').disabled=running()||mode==='stopping'
 $('#journal').innerHTML=icon('logs')
 $('#journal').classList.toggle('unread',!read)
 $('#content').scrollTop=0
 if(page===0)dashboard()
 else {logs(false);settings()}
 theme()
}
function settings(){
 const setting=(name,control,help='')=>`<div class="setting"><div>${name}<small>${help}</small></div>${control}</div>`
 const group=(name,...rows)=>'<h3>'+name+'</h3><div class="group">'+rows.join('')+'</div>'
 const check='<input type="checkbox" checked>'
 const button=(text,action,style='glass')=>`<button class="${style}" data-do="${action}">${text}</button>`
 const num=n=>'<input type="number" value="'+n+'">'
 const select=(arr,k=0)=>'<select>'+arr.map((t,i)=>'<option '+(k===i?'selected':'')+'>'+t+'</option>').join('')+'</select>'
 const goal=(name,k)=>group(name,setting('目标来源',select(['跳过','应训学时','自定义'],k),k===2?'已获 22.5 学时':'本次不安排此类课程'),'<div class="setting goal" '+(k===2?'':'hidden')+'><div>目标值</div><div class="row">'+select(['总目标','追加学时'])+num(24)+' 学时</div></div>')
 let html=''
 switch(page){
 case 1:
  html='<p>按学时目标安排课程，或粘贴指定的学习链接。</p><div class="segments">'+button('自动学习','auto',!draftManual?'chosen':'')+button('手动链接','manual',draftManual?'chosen':'')+'</div>'
  html+=draftManual?group('学习链接',setting('每行一个链接','<textarea placeholder="粘贴课程、专题班、训练营或考试链接"></textarea>','此原型不访问链接。')):goal('集中培训',2)+goal('网络自学',0)+group('课程标签',setting('上次选择','<span>人工智能　 数据科学</span>','开始时可以重新选择。'))
  break
 case 2:
  html='<p>仅展示表单样式，请勿输入真实凭据。</p>'+group('登录方式',setting('登录',select(['自动登录','手动登录'])),setting('账号','<input placeholder="演示账号" autocomplete="off">'),setting('密码','<input type="password" placeholder="已保存" autocomplete="off">','留空沿用已保存的密码。'))
  break
 case 3:
  html='<p>调整学习线程数和浏览器运行环境。</p>'+group('运行',setting('并发线程',num(4),'可设置 1 至 20 个线程。'),setting('后台运行',check))+group('浏览器',setting('浏览器类型',select(['本地 Chrome','内置 Chromium'])),setting('Chrome 路径',button('选择…','demo'),'自动查找本地应用。'))
  break
 case 4:
  html='<p>仅展示表单样式，请勿输入真实密钥。</p>'+group('DeepSeek',setting('自动答题',check),setting('API Key','<input type="password" placeholder="已保存" autocomplete="off">'),setting('模型','<input value="deepseek-flash">'),setting('深度思考','<input type="checkbox">'),setting('连接状态',button('测试连接','demo')))+group('交卷延时',setting('每题等待','<div class="row">'+num(10)+' 至 '+num(20)+' 秒</div>','每项应在 0 至 600 秒之间。'))
  break
 case 5:
  html=group('外观',setting('主题','<div class="segments">'+button('跟随系统','system','')+button('浅色','day',night?'':'chosen')+button('深色','night',night?'chosen':'')+'</div>'),setting('减少动态效果','<input type="checkbox" id="reduce" '+(root.classList.contains('reduce')?'checked':'')+'>'))+group('软件更新',setting('润物 Moisten',button('检查更新','demo'),'原生 macOS 版本'))
 }
 if(running()&&page!==5)html+='<p style="margin-top:18px">保存后，将先安全停止当前任务，再按新配置重新开始。</p>'
 if(page!==5)html+='<div class="actions">'+(page===1?button('保存','demo'):'')+button(page===1?(running()?'保存并重新开始':'保存并开始'):(running()?'保存并重新开始':'保存'),'save','primary')+'</div>'
 $('#content').innerHTML='<div class="form">'+html+'</div>'
 document.querySelectorAll('.setting input,.setting select,.setting textarea').forEach(el=>el.setAttribute('aria-label',el.closest('.setting').firstChild.firstChild.textContent))
}
function toast(text){
 clearTimeout(toastTimer);$('#toast').textContent=text;$('#toast').className='on'
 toastTimer=setTimeout(()=>$('#toast').className='',1900)
}
function stop(){
 $('dialog').innerHTML='<h2>停止学习？</h2><p>当前任务会在安全检查点停止，已完成的进度会保留。</p><div class="row"><button class="end glass" autofocus data-do="keep">继续学习</button><button class="danger" data-do="stop">停止</button></div>'
 $('dialog').showModal()
}
function showLogs(){
 const show=$('#logs').hidden
 if(page!==0){page=0;render()}
 logs(show)
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button')
 if(!b)return
 if(b.dataset.focus!==undefined){
   Flux.pulse()
   const k=Number(b.dataset.focus)
   const h=$('.copy h1'),v=[68,42,86][k]
   h.title=h.textContent=classes[k]
   $('.copy .line span').textContent=v+'%'
   $('.copy .track i').style.transform='scaleX('+v/100+')'
   $('.hint').textContent='当前课程 · 预计还需 '+[12,26,5][k]+' 分钟'
   if(!root.matches('.keyboard,.reduce')&&!matchMedia('(prefers-reduced-motion:reduce)').matches)
     h.animate([{opacity:.2,transform:'translateY(5px)'},{opacity:1,transform:'none'}],{duration:200,easing:'cubic-bezier(.23,1,.32,1)'})
   return
 }
 if(b.dataset.page!==undefined){page=+b.dataset.page;draftManual=manual;render();return}
 switch(b.dataset.do||b.id){
 case 'theme':night=!night;theme();if(page===5)settings();break
 case 'journal':showLogs();break
 case 'sync':mode='ready';page=0;render();toast('演示同步 · 未连接学习平台');break
 case 'expand':$('#logs').classList.toggle('expanded');break
 case 'close':logs(false);break
 case 'copy':
  try{await navigator.clipboard.writeText($('#entries').innerText);toast('已复制模拟日志')}catch{toast('请手动选择日志并复制')}
  break
 case 'manual':case 'auto':draftManual=b.dataset.do==='manual';settings();break
 case 'system':case 'day':case 'night':
  night=b.dataset.do==='system'?matchMedia('(prefers-color-scheme:dark)').matches:b.dataset.do==='night'
  theme();settings();break
 case 'demo':toast('交互演示 · 不保存或发送数据');break
 case 'run':if(running()){stop();break}
  if(mode==='failed'){mode='ready';render();break}
  mode='running';render();break
 case 'save':if(page===1)manual=draftManual;mode='running';page=0;render();toast('模拟运行 · 设置未写入');break
 case 'answered':$('dialog').close();toast('已模拟答复');break
 case 'keep':$('dialog').close();break
 case 'stop':$('dialog').close();mode='stopping';render()
   setTimeout(()=>{if(mode==='stopping'){mode='stopped';render()}},950);break
 }
})
document.addEventListener('change',e=>{
 if(e.target.id==='reduce')root.classList.toggle('reduce',e.target.checked)
 const goal=e.target.closest('.setting')?.nextElementSibling
 if(goal?.classList.contains('goal')){
  goal.hidden=e.target.selectedIndex!==2
  goal.previousElementSibling.querySelector('small').textContent=['本次不安排此类课程','从学习中心读取应训值','可选择总目标或追加学时'][e.target.selectedIndex]
 }
})
document.addEventListener('pointerdown',()=>root.classList.remove('keyboard'))
document.addEventListener('keydown',e=>{
 root.classList.add('keyboard')
 if($('dialog').open)return
 if(page===0 && /^[1-5]$/.test(e.key)&&!e.metaKey&&!e.ctrlKey&&!e.altKey){
   mode=['ready','running','stopped','completed','failed'][+e.key-1]
   render()
 }
 if(e.metaKey&&e.altKey&&e.code==='KeyL'){e.preventDefault();showLogs()}
 if(e.key==='Escape')logs(false)
})
function pending(){
 $('dialog').innerHTML='<div class="row"><small>待确认事项　1 / 2</small><select aria-label="切换待确认事项"><option>从断点继续</option><option>选择课程标签</option></select></div><section id="question"></section><button data-do="keep" class="end">退出演示</button>'
 const q=()=>{
  const tags=$('dialog select').selectedIndex
  $('#question').innerHTML='<h2 style="margin-top:20px">'+(tags?'选择课程标签':'从断点继续')+'</h2><p>'+(tags?'上次选择了「人工智能」和「数据科学」。':'上次学习到第 6 页。')+'</p><small>演示剩余 10 秒 · '+(tags?'到时使用上次选择':'到时继续第 6 页')+'</small><div class="actions" style="margin-bottom:14px">'+(tags?'<button data-do="answered">跳过</button><button data-do="answered" class="glass">重新选择</button><button class="primary" data-do="answered">使用上次选择</button>':'<button data-do="answered" class="glass">从第 1 页开始</button><button data-do="answered" class="primary">继续第 6 页</button>')+'</div>'
 }
 $('dialog select').onchange=q;q();$('dialog').showModal()
}
if(params.has('prompt'))pending()
if(params.has('demo')){
 const tools=document.createElement('div')
 tools.className='demo'
 tools.innerHTML='<small>状态演示</small>'+['待机','运行','停止','完成','失败','待确认'].map((t,i)=>'<button data-mode="'+i+'">'+t+'</button>').join('')
 tools.onclick=e=>{
  if(e.target.dataset.mode===undefined)return
  if(+e.target.dataset.mode===5){pending();return}
  page=0;mode=['ready','running','stopped','completed','failed'][+e.target.dataset.mode];render()
 }
 document.body.append(tools)
}
$('#content').onscroll=()=>$('header').classList.toggle('scrolled',$('#content').scrollTop>4)
render()
if(params.has('logs'))logs(true)
if(params.has('stop'))stop()
