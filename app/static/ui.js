(()=>{
const still=matchMedia('(prefers-reduced-motion:reduce)').matches;
const make=(t,c,p)=>{const e=document.createElement(t);e.className=c;p&&p.append(e);return e};
const watch=(node,fn)=>new MutationObserver(fn).observe(node,{childList:true,subtree:true,characterData:true});
if(window.Chart){Chart.defaults.color='#8fa8d0';Chart.defaults.borderColor='#7cc8ff22'}

const toasts=make('div','',document.body);toasts.id='toasts';toasts.setAttribute('role','alert');
window.alert=m=>{const t=make('div','toast',toasts);t.textContent=m;setTimeout(()=>t.remove(),4500)};

document.addEventListener('click',e=>{const b=e.target.closest('button,a.btn');if(!b||still)return;
 const r=b.getBoundingClientRect(),s=make('i','rip',b);s.style.left=e.clientX-r.left+'px';s.style.top=e.clientY-r.top+'px';setTimeout(()=>s.remove(),600)});

// hero: scattered "raw" points settle into a clean grid
const hero=$('.hero'),cv=make('canvas','',hero),ctx=cv.getContext('2d');cv.setAttribute('aria-hidden','true');
const pts=Array.from({length:160},(_,i)=>({c:i%32,r:i/32|0,x:Math.random(),y:Math.random()}));
function draw(t){if(cv.offsetWidth){cv.width=cv.offsetWidth;cv.height=220;
 const k=still?1:Math.min(1,Math.max(0,.5-Math.cos(t/1800)*.9)),e=k*k*(3-2*k);
 for(const p of pts){const x=(p.x+(((p.c+.5)/32)-p.x)*e)*cv.width,y=(p.y+(((p.r+.5)/5)-p.y)*e)*200+10;
  ctx.fillStyle=e>.95?'#5ff0ff':p.c%3?'#8fb4ff':'#c4a5ff';ctx.beginPath();ctx.arc(x,y,3,0,7);ctx.fill()}}
 if(!still)requestAnimationFrame(draw)}
requestAnimationFrame(draw);

const steps=make('div','steps');$('#drop').before(steps);
['Upload','Review','Clean','Export'].forEach(n=>make('span','',steps).textContent=n);
function step(){const n=$('#result').childElementCount?4:!$('#live').hidden?3:$('#out').childElementCount?2:1;
 [...steps.children].forEach((s,i)=>s.classList.toggle('on',i<n))}
['#out','#result','#log'].forEach(s=>watch($(s),step));step();

const skel=make('div','skel');$('#msg').after(skel);skel.hidden=true;
watch($('#msg'),()=>skel.hidden=!$('#msg').textContent.startsWith('Analyzing'));

// search and pagination for longer tables
function enhance(root){root.querySelectorAll('.wide:not([data-x])').forEach(w=>{w.dataset.x=1;
 const rows=[...w.querySelectorAll('tr')].slice(1);if(rows.length<=8)return;
 const bar=make('div','tools'),q=make('input','',bar),prev=make('button','',bar),next=make('button','',bar),info=make('span','',bar);
 q.placeholder='Search rows';prev.textContent='Previous';next.textContent='Next';w.before(bar);let page=0;
 const paint=()=>{const m=rows.filter(r=>r.textContent.toLowerCase().includes(q.value.toLowerCase())),n=Math.max(1,Math.ceil(m.length/8));
  page=Math.min(Math.max(page,0),n-1);rows.forEach(r=>r.hidden=true);m.slice(page*8,page*8+8).forEach(r=>r.hidden=false);info.textContent=`Page ${page+1} of ${n}`};
 q.oninput=()=>{page=0;paint()};prev.onclick=()=>{page--;paint()};next.onclick=()=>{page++;paint()};paint()})}
['#out','#result','#hist'].forEach(s=>watch($(s),()=>enhance($(s))));

watch($('#kpis'),()=>$('#kpis').querySelectorAll('b:not([data-x])').forEach(b=>{b.dataset.x=1;const end=+b.textContent;if(still||!end)return;
 const t0=performance.now(),tick=t=>{const k=Math.min(1,Math.max(0,(t-t0)/900));b.textContent=Math.round(end*k);k<1&&requestAnimationFrame(tick)};requestAnimationFrame(tick)}));

function mark(){document.querySelectorAll('#nav a').forEach(a=>a.classList.toggle('on',a.hash===(location.hash||'#home')));
 const view=[...document.querySelectorAll('[data-v]')].find(e=>!e.hidden);
 if(view&&window.gsap&&!still)gsap.fromTo(view,{opacity:0,y:18},{opacity:1,y:0,duration:.45,clearProps:'all'})}
watch($('#nav'),mark);mark();
})();
