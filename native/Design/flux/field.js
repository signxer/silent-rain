// FLUX / original CPU reference renderer. Coordinates in CSS points.
// Reference for the procedural pages in native/App/FluxField.swift.
const Flux=(()=>{
 const {cos,sin,PI,max,min,abs,sqrt}=Math, tau=2*PI,clamp=x=>max(0,min(1,x))
 let seed=918
 const random=()=> (seed=seed*16807%2147483647)/2147483647
 const dust=Array.from({length:660},()=>[random(),random(),random(),random()*tau])
 const colors=[
  ['#164bd8','#137ae1','#299dee','#007e9e','#00acb3','#00c7b0'],
  ['#286bff','#42abff','#9cebff','#03afbf','#23e5d6','#a0fff2']
 ]
 function paint(canvas,dark,t,{intro=1,burst=0,impulse=0,x=0,y=0,art=false}={}){
   const w=canvas.clientWidth||956,h=canvas.clientHeight||366
   const ratio=2
   if(canvas.width!==w*ratio||canvas.height!==h*ratio){canvas.width=w*ratio;canvas.height=h*ratio}
   const ctx=canvas.getContext('2d',{alpha:false})
   ctx.setTransform(ratio,0,0,ratio,0,0)
   const cx=w*(art?.777:w<800?.765:.736),cy=h*(w<800?.515:.485)
   const size=.93*min(h/366,w/865), colorset=colors[+dark]
   ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over'
   ctx.fillStyle=dark?'#081529':'#eff7ff';ctx.fillRect(0,0,w,h)
   function glow(a,b,r,rgb,power){
    const gradient=ctx.createRadialGradient(a,b,0,a,b,r)
    gradient.addColorStop(0,'rgba('+rgb+','+power+')')
    gradient.addColorStop(1,'rgba('+rgb+',0)')
    ctx.fillStyle=gradient;ctx.fillRect(a-r,b-r,r*2,r*2)
   }
   glow(cx-92,cy+36,300,dark?'9,83,201':'96,162,255',dark?.42:.28)
   glow(cx+104,cy-27,238,dark?'1,185,185':'104,255,243',dark?.22:.36)
   glow(cx+77,cy+140,214,'98,57,225',dark?.27:.14)
   // Faint point lattice. No lines or text.
   ctx.fillStyle=dark?'#78cfff':'#4482b0'
   for(let i=0;i<w;i+=16)for(let j=0;j<h;j+=16){
    ctx.globalAlpha=.22*clamp((i/w-.28)*4);ctx.fillRect(i,j,1,1)
   }
   ctx.globalCompositeOperation=dark?'lighter':'source-over'
   for(const [a,b,c,d] of dust){
    const px=w*(.32+.7*a)+sin(t*.37+d)*11,py=b*h+cos(t*.27+d)*9
    const dot=.45+c*c*1.45
    ctx.fillStyle=colorset[Math.floor(c*5)]
    ctx.globalAlpha=(.3+.22*sin(t*.85+d))*clamp((a-.12)*5)
    ctx.fillRect(px,py,dot,dot)
   }
   // Two travelling surfaces, with light running along their ridges.
   for(let layer=0;layer<2;layer++){
    for(let i=0;i<200;i++){
     const a=i/200,px=w*(.285+.72*a)
     const light=max(0,cos(10*a-t*.82))**12
     const weight=clamp((a-.14)*3.6)*(1-.86*clamp((140*size-abs(px-cx))/55))
     if(!weight)continue
     for(let j=0;j<21;j++){
      const v=j/20,b=a*9+v*1.92+t*.31+layer*2.3
      const py=cy+h*(.10+.24*v-.21*a+.15*sin(b)+.08*cos(v*4-a*5+t*.37)-layer*.08)
      ctx.fillStyle=colorset[layer?2:4];ctx.globalAlpha=(.1+.32*(1-v)+light*.17)*weight
      const r=(1.34-v*.55+light*.35)*size
      ctx.fillRect(px,py,r,r)
     }
    }
   }
   // Open sheets share a spine. All edges dissolve into the field.
   const small=w<780,cols=small?38:50,rows=small?52:66
   const k=min(w/920,h/360),release=sin(clamp(burst)*PI),scatter=(1-intro)*46
   for(const side of [-1,1]){
    const phase=t*1.05+side*.75,base=side<0?0:3
    for(let i=0;i<=cols;i++){
     const u=i/cols,open=clamp(intro*1.35-u*.35),arch=sin(u*PI)
     const top=-53-53*(1-(1-u)**3)-5*u,bottom=109-(side<0?43:37)*(1-(1-u)**3)-5*u
     const lift=u*(10*sin(phase-2*u)+7*y+9*impulse+10*release)
     for(let j=0;j<=rows;j++){
      const v=j/rows,corner=max(0,1-min(v,1-v)*5)
      const curl=arch*(9*sin(phase-4*u+2*v)+side*4*x)
      const width=(side<0?137:125)*u-(v<.5?12:17)*corner**2*u*u+curl
      const dist=.75+2*(1-v)+1.5*sin(v*PI)+width*(1+side*x*.055+.025*cos(phase-u))
      const dy=top+(bottom-top)*v-lift*(1-.4*v)+11*arch*sin(phase-4*u+v*1.4)
      const drift=max(0,1-min(u*15,(1-u)*5,v*9,(1-v)*9))
      const seed=(i*271+j*79)*side,noise=sin(seed*34.7)
      const dispersion=drift**2*(.55+.45*noise)*(.32+.55*u)
      const px=cx+k*(5+6*sin(v*PI)+side*dist*(.63+.37*open)+dispersion*25*sin(seed+t*.7))+scatter*sin(i*54+j*17)
      const py=cy+k*(dy+2.5*sin(t*.9)+dispersion*18*cos(seed*2.15-t*.52))+scatter*sin(i*34+j*81)
      const scan=max(0,cos(4.5*u-t*1.7+.3*side+v*.98))**14
      const light=.54*(1-v)+.28*u+.22*sin(5*u-2*v+phase)
      const highlight=scan*.48+release*.35
      ctx.fillStyle=colorset[base+min(2,max(0,Math.floor((light+highlight)*2.1)))]
      ctx.globalAlpha=clamp(.62+light*.32+highlight)*open*(1-drift*.83)
      const d=(1.38+.39*light+.48*scan+.16*noise)*(small?1.28:1)*k
      ctx.fillRect(px,py,d,d)
      if(burst>0&&burst<1&&(i*11+j*7)%17===0){
       const step=burst*(36+24*sin(i+j*3))*k
       ctx.globalAlpha=1-burst
       ctx.fillRect(px+side*step,py-step*(.5+v),d,d)
      }
     }
    }
   }
   ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1
 }
 let dispose=()=>{},kick=()=>{}
 function mount(canvas,dark,mode='running',art=false){
  dispose()
  if(!canvas)return
  const motion=matchMedia('(prefers-reduced-motion: reduce)')
  let handle=0,prev=0,elapsed=0,trigger=-2,tx=0,ty=0,x=0,y=0
  const blocked=()=>motion.matches||document.documentElement.classList.contains('reduce')
  const paused=()=>blocked()||document.hidden||document.querySelector('dialog[open]')||canvas.getBoundingClientRect().bottom<0
  const running=mode==='running'
  function frame(now){
    if(!canvas.isConnected)return
    const moving=running||(mode==='completed' && elapsed<1.25)
    if(!prev||now-prev>=1000/24-1){
      elapsed+=prev?min(.08,(now-prev)/1000):0
      prev=now;x+=(tx-x)*.12;y+=(ty-y)*.12
      const intro=blocked()||!running?1:1-(1-min(1,elapsed/.72))**4
      const burst=blocked()||mode!=='completed'||elapsed>=1.2?0:elapsed/1.2
      paint(canvas,dark,blocked()?0:elapsed,{intro,burst,impulse:Math.exp(-5*(elapsed-trigger)),x,y,art})
    }
    if(moving&&!paused())handle=requestAnimationFrame(frame)
    else prev=0
  }
  function refresh(){cancelAnimationFrame(handle);prev=0;frame(performance.now())}
  function move(e){
    const box=canvas.getBoundingClientRect()
    tx=clamp((e.clientX-box.left)/box.width)*2-1
    ty=clamp((e.clientY-box.top)/box.height)*2-1
  }
  function leave(){tx=ty=0}
  const parent=canvas.parentElement.parentElement
  parent.addEventListener('pointermove',move);parent.addEventListener('pointerleave',leave)
  const resize=new ResizeObserver(refresh);resize.observe(canvas)
  const visible=new IntersectionObserver(refresh);visible.observe(canvas)
  const dialog=document.querySelector('dialog')
  const observer=new MutationObserver(refresh)
  if(dialog)observer.observe(dialog,{attributes:true,attributeFilter:['open']})
  document.addEventListener('visibilitychange',refresh);motion.addEventListener('change',refresh)
  kick=()=>{if(!blocked())trigger=elapsed}
  dispose=()=>{
    cancelAnimationFrame(handle);resize.disconnect();visible.disconnect();observer.disconnect()
    parent.removeEventListener('pointermove',move);parent.removeEventListener('pointerleave',leave)
    document.removeEventListener('visibilitychange',refresh);motion.removeEventListener('change',refresh)
  }
  refresh()
 }
 return {mount,paint,pulse:()=>kick()}
})()
