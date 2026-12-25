import fs from 'node:fs'
const data=JSON.parse(fs.readFileSync('data.json')),all=data.flatMap(c=>c.items),N=all.length,cnt=[0,1,2,3].map(s=>all.filter(x=>x[1]===s).length)
const STAR='M73 157 L180 0 L264 157 L177 42Z',ORB='M0 142 C74 98 316 66 316 30 C316 15 271 14 236 20 C285 8 330 14 330 30 C330 70 82 104 0 142Z'
const LAB=['CPU and CUDA','One backend','Partial','Not started']
// One petal per chapter, one dot per capability, the most finished nearest the centre.
const geo=`function flower(chapters,r0,step){return chapters.map(function(c,i){var mid=(-90+360*i/chapters.length)*Math.PI/180,w=(360/chapters.length-6)*Math.PI/180,r=r0,k=0,dots=[];while(k<c.items.length){var cap=Math.floor(r*w/step)+1,n=Math.min(cap,c.items.length-k);for(var j=0;j<n;j++){var a=mid+(j-(n-1)/2)*step/r;dots.push({x:+(r*Math.cos(a)).toFixed(1),y:+(r*Math.sin(a)).toFixed(1),item:c.items[k+j]})}k+=n;r+=step}var R=r+6,cs=Math.cos(mid),sn=Math.sin(mid);return{c:c,i:i,dots:dots,R:R,lx:+(R*cs).toFixed(1),ly:+(R*sn+(sn>0.5?14:sn<-0.5?-4:5)).toFixed(1),anchor:cs>0.2?'start':cs<-0.2?'end':'middle'}})}`
const flower=new Function(geo+';return flower')()
const dark={bg:'#082E85',deep:'#06236A',ink:'#F5F7FB',soft:'#C9D6F7',dots:['#FFFFFF','#7FA8FF','#FF8A66','none'],line:'#8FA5DD',hole:'#082E85'}
const light={bg:'#F5F7FB',deep:'#E4EAF7',ink:'#0A1F54',soft:'#41527F',dots:['#082E85','#6E97F0','#EB5E30','none'],line:'#8595BF',hole:'#F5F7FB'}
const FONT="'Red Hat Display', 'Segoe UI', system-ui, sans-serif"
const page=(title,props,body,script,extra='')=>`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>${title}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@500;700;800&display=swap">
<style>
body{margin:0}
a{color:inherit}a:hover{opacity:.8}
button,input{font:inherit}
button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid #FF8A66;outline-offset:2px}
circle{transition:opacity .25s}
input::placeholder{color:inherit;opacity:.75}
${extra}@media (prefers-reduced-motion:reduce){circle{transition:none;animation:none!important}}
</style>
</helmet>
${body}
</x-dc>
<script type="text/x-dc" data-dc-script data-props='${JSON.stringify(props)}'>
${script}
</script>
</body>
</html>
`
const logic=(t,sel,r=6)=>`const DATA=${JSON.stringify(data.map(c=>({id:c.id,name:c.name,items:c.items.map(x=>[x[0],x[1],x[4]])})))};
const LAB=${JSON.stringify(LAB)},T=${JSON.stringify(t)};
${geo}
const PETALS=flower(DATA,100,17);
class Component extends DCLogic {
  constructor(p){super(p);this.state={sel:${sel},only:-1,q:'',hot:null}}
  renderVals(){
    const s=this.state,q=s.q.trim().toLowerCase(),on=d=>(s.only<0||d[1]===s.only)&&(!q||d[0].toLowerCase().includes(q));
    const dots=PETALS.flatMap(p=>p.dots.map(d=>({x:d.x,y:d.y,fill:d.item[1]===3?T.hole:T.dots[d.item[1]],stroke:d.item[1]===3?T.line:T.dots[d.item[1]],o:on(d.item)?1:.13,r:s.hot===d.item?9:${r},
      enter:()=>this.setState({hot:d.item}),leave:()=>this.setState({hot:null}),pick:()=>this.setState({sel:p.i})})));
    const labels=PETALS.map(p=>({x:p.lx,y:p.ly,anchor:p.anchor,name:p.c.name,weight:p.i===s.sel?800:500,fill:p.i===s.sel?T.ink:T.soft}));
    const chapters=DATA.map((c,i)=>{const n=c.items.filter(on).length;return{name:c.name,n,pressed:i===s.sel?'true':'false',bg:i===s.sel?T.ink:'transparent',fg:i===s.sel?T.bg:T.ink,pick:()=>this.setState({sel:i})}});
    const keys=LAB.map((name,i)=>({name,n:DATA.reduce((a,c)=>a+c.items.filter(x=>x[1]===i).length,0),fill:i===3?T.hole:T.dots[i],stroke:i===3?T.line:T.dots[i],pressed:s.only===i?'true':'false',bg:s.only===i?T.deep:'transparent',edge:s.only===i?T.ink:T.line,pick:()=>this.setState({only:s.only===i?-1:i})}));
    const c=DATA[s.sel],groups=LAB.map((name,i)=>({name,fill:i===3?T.hole:T.dots[i],stroke:i===3?T.line:T.dots[i],items:c.items.filter(x=>x[1]===i&&on(x)).map(x=>({t:x[0]}))})).filter(g=>g.items.length).map(g=>({...g,n:g.items.length}));
    const found=DATA.reduce((a,c)=>a+c.items.filter(on).length,0);
    return{dots,labels,chapters,keys,groups,none:groups.length===0,sel:c.name,total:c.items.length,done:c.items.filter(x=>x[1]===0).length,
      info:s.hot?s.hot[0]:q||s.only>=0?found+' of ${N} shown':'Point at a dot to name it',info2:s.hot?LAB[s.hot[1]]+(s.hot[2]?' · '+s.hot[2]:''):'One dot is one capability. Finished work sits at the centre.',
      q:s.q,type:e=>this.setState({q:e.target.value})};
  }
}`
const svg=(t,vb,w)=>`<svg viewBox="${vb}" role="img" aria-label="Twelve petals of dots, one petal per chapter and one dot per capability" style="display: block; width: 100%; height: auto; ${w}">
<sc-for list="{{ dots }}" as="d" hint-placeholder-count="60"><circle cx="{{ d.x }}" cy="{{ d.y }}" r="{{ d.r }}" fill="{{ d.fill }}" stroke="{{ d.stroke }}" stroke-width="1.6" opacity="{{ d.o }}" onMouseEnter="{{ d.enter }}" onMouseLeave="{{ d.leave }}" onClick="{{ d.pick }}" style="cursor: pointer"></circle></sc-for>
<sc-for list="{{ labels }}" as="l" hint-placeholder-count="12"><text x="{{ l.x }}" y="{{ l.y }}" text-anchor="{{ l.anchor }}" fill="{{ l.fill }}" font-weight="{{ l.weight }}" font-size="15.5">{{ l.name }}</text></sc-for>
<g transform="translate(-53,-41) scale(.31)" fill="${t.ink}"><path d="${STAR}"></path><path d="${ORB}"></path></g>
</svg>`
const keys=t=>`<div style="display: flex; flex-wrap: wrap; gap: 10px"><sc-for list="{{ keys }}" as="k" hint-placeholder-count="4"><button type="button" aria-pressed="{{ k.pressed }}" onClick="{{ k.pick }}" style="display: flex; align-items: center; gap: 9px; min-height: 44px; padding: 0 16px; border-radius: 22px; border: 1.5px solid {{ k.edge }}; background: {{ k.bg }}; color: ${t.ink}; font-size: 15px; font-weight: 500; cursor: pointer"><svg width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" fill="{{ k.fill }}" stroke="{{ k.stroke }}" stroke-width="1.6"></circle></svg><span>{{ k.name }}</span><b style="font-weight: 800">{{ k.n }}</b></button></sc-for></div>`
const chips=t=>`<div style="display: flex; flex-wrap: wrap; gap: 4px"><sc-for list="{{ chapters }}" as="c" hint-placeholder-count="12"><button type="button" aria-pressed="{{ c.pressed }}" onClick="{{ c.pick }}" style="min-height: 44px; padding: 0 14px; border: 0; border-radius: 22px; background: {{ c.bg }}; color: {{ c.fg }}; font-size: 15px; font-weight: 700; cursor: pointer">{{ c.name }} <span style="font-weight: 500">{{ c.n }}</span></button></sc-for></div>`
const groups=t=>`<div style="display: flex; flex-direction: column; gap: 26px"><sc-for list="{{ groups }}" as="g" hint-placeholder-count="3"><div style="display: flex; flex-wrap: wrap; gap: 12px 28px"><h3 style="flex: 0 0 170px; margin: 0; padding-top: 7px; display: flex; align-items: center; align-self: flex-start; gap: 10px; font-size: 16px; font-weight: 700"><svg width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" fill="{{ g.fill }}" stroke="{{ g.stroke }}" stroke-width="1.6"></circle></svg>{{ g.name }}</h3><div style="flex: 1 1 420px; min-width: 0; display: flex; flex-wrap: wrap; gap: 8px"><sc-for list="{{ g.items }}" as="m" hint-placeholder-count="8"><span style="padding: 7px 14px; border-radius: 18px; background: ${t.bg}; font-size: 15px; line-height: 1.35; font-weight: 500">{{ m.t }}</span></sc-for></div></div></sc-for><sc-if value="{{ none }}" hint-placeholder-val="{{ false }}"><p style="margin: 0; font-size: 16px">Nothing in this chapter matches.</p></sc-if></div>`
const d=dark,l=light
const main=page('Atomiverse roadmap',{$preview:{width:1440,height:1660}},`<div style="background: ${d.bg}; color: ${d.ink}; font-family: ${FONT}; min-height: 100%">
<div style="max-width: 1320px; margin: 0 auto; padding: 56px max(5vw, 16px) 40px; box-sizing: border-box; display: flex; flex-wrap: wrap; align-items: center; gap: 32px 56px">
<div style="flex: 1 1 400px; min-width: 0; display: flex; flex-direction: column; gap: 26px">
<p style="margin: 0; font-size: 18px; font-weight: 700">Atomiverse roadmap</p>
<h1 style="margin: 0; font-size: clamp(36px, 4.4vw, 58px); line-height: 1.04; font-weight: 800; letter-spacing: -0.02em">${cnt[0]} methods already run on both CPU and GPU</h1>
<p style="margin: 0; max-width: 34em; font-size: 17px; line-height: 1.55; color: ${d.soft}">The engine tracks ${N} capabilities in twelve chapters, from force fields to coupled cluster. ${cnt[1]} more work on one backend, and ${cnt[3]} are still open.</p>
${keys(d)}
<label for="find" style="display: flex; flex-direction: column; gap: 8px; font-size: 15px; font-weight: 700">Find a method<input id="find" type="search" placeholder="PBE, Langevin, CCSD(T)" value="{{ q }}" onInput="{{ type }}" style="height: 48px; box-sizing: border-box; padding: 0 18px; max-width: 380px; border: 1.5px solid ${d.line}; border-radius: 24px; background: ${d.deep}; color: ${d.ink}; font-size: 16px; font-weight: 500"></label>
</div>
<div style="flex: 1 1 560px; min-width: 0; display: flex; flex-direction: column; gap: 10px">
${svg(d,'-400 -350 800 690','')}
<div aria-live="polite" style="min-height: 50px; text-align: center"><p style="margin: 0; font-size: 18px; font-weight: 800">{{ info }}</p><p style="margin: 2px 0 0; font-size: 15px; color: ${d.soft}">{{ info2 }}</p></div>
</div>
</div>
<div style="background: ${d.deep}"><div style="max-width: 1320px; margin: 0 auto; padding: 36px max(5vw, 16px) 64px; box-sizing: border-box; display: flex; flex-direction: column; gap: 30px">
${chips(d)}
<h2 style="margin: 0; font-size: 34px; line-height: 1.1; font-weight: 800; letter-spacing: -0.01em">{{ sel }}: {{ done }} of {{ total }} on both backends</h2>
${groups(d)}
</div></div>
</div>`,logic(dark,4))
const widget=page('Roadmap widget for docs',{$preview:{width:760,height:820}},`<div style="background: ${l.bg}; color: ${l.ink}; font-family: ${FONT}; padding: 26px 24px 22px; box-sizing: border-box; display: flex; flex-direction: column; gap: 14px; min-height: 100%">
<h2 style="margin: 0; font-size: 26px; line-height: 1.12; font-weight: 800; letter-spacing: -0.01em">${cnt[0]} of ${N} capabilities run on both CPU and GPU</h2>
${keys(l)}
${svg(l,'-400 -350 800 690','max-height: 560px')}
<div aria-live="polite" style="min-height: 48px; text-align: center"><p style="margin: 0; font-size: 17px; font-weight: 800">{{ info }}</p><p style="margin: 2px 0 0; font-size: 14px; color: ${l.soft}">{{ info2 }}</p></div>
</div>`,logic(light,4,6.4))
// The README card: one static SVG with CSS motion, no script and no web font, so that GitHub shows it as an image.
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;')
const petals=(t,cx,cy,k,labels)=>`<g transform="translate(${cx},${cy}) scale(${k})">${flower(data,100,17).map(p=>`<g class="p" style="animation-delay:${(p.i*.5).toFixed(1)}s">${p.dots.map(q=>{const s=q.item[1];return`<circle cx="${q.x}" cy="${q.y}" r="6" fill="${s===3?t.hole:t.dots[s]}"${s===3?` stroke="${t.line}" stroke-width="1.8"`:''}/>`}).join('')}</g>${labels?`<text x="${p.lx}" y="${p.ly}" text-anchor="${p.anchor}" fill="${t.soft}" font-size="19" font-weight="600">${esc(p.c.name)}</text>`:''}`).join('')}<g transform="translate(-53,-41) scale(.31)" fill="${t.ink}"><path d="${STAR}"/><path d="${ORB}"/></g></g>`
const css=`.p{animation:b 6s ease-in-out infinite}@keyframes b{0%,24%,100%{opacity:1}12%{opacity:.45}}@media (prefers-reduced-motion:reduce){.p{animation:none}}`
const SYS="'Red Hat Display','Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
const card=(t,style)=>`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 440" width="880" height="440" role="img" aria-label="Atomiverse roadmap: ${cnt[0]} of ${N} capabilities run on both CPU and CUDA, ${cnt[1]} on one backend, ${cnt[2]} are partial and ${cnt[3]} are open" font-family="${SYS}">${style?`<style>${css}</style>`:''}<rect width="880" height="440" rx="20" fill="${t.bg}"/><text x="44" y="70" font-size="17" font-weight="700" fill="${t.ink}">Atomiverse roadmap</text><text x="40" y="176" font-size="104" font-weight="800" letter-spacing="-3" fill="${t.ink}">${cnt[0]}</text><text x="44" y="212" font-size="21" font-weight="700" fill="${t.ink}">of ${N} capabilities run on</text><text x="44" y="239" font-size="21" font-weight="700" fill="${t.ink}">both CPU and GPU</text>${LAB.slice(1).map((n,i)=>`<circle cx="51" cy="${284+i*30}" r="6.5" fill="${i===2?t.hole:t.dots[i+1]}"${i===2?` stroke="${t.line}" stroke-width="1.8"`:''}/><text x="68" y="${290+i*30}" font-size="16" fill="${t.soft}"><tspan font-weight="800" fill="${t.ink}">${cnt[i+1]}</tspan> ${n.toLowerCase()}</text>`).join('')}<text x="44" y="398" font-size="15" font-weight="700" fill="${t.ink}">Open the interactive map →</text>${petals(t,588,222,.67,true)}</svg>`
const strip=(t)=>{let x=24;const W=832-11*8;const seg=data.map(c=>{const w=W*c.items.length/N,b=[0,1,2,3].map(s=>c.items.filter(i=>i[1]===s).length);let y=x;const r=b.map((n,s)=>{const q=w*n/c.items.length,o=n?`<rect x="${y.toFixed(1)}" y="44" width="${q.toFixed(1)}" height="22" fill="${s===3?t.deep:t.dots[s]}"/>`:'';y+=q;return o}).join('');x+=w+8;return r}).join('');return`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 90" width="880" height="90" role="img" aria-label="Atomiverse progress by chapter" font-family="${SYS}"><rect width="880" height="90" rx="14" fill="${t.bg}"/><text x="24" y="30" font-size="15" font-weight="700" fill="${t.ink}">Atomiverse roadmap</text><text x="856" y="30" text-anchor="end" font-size="15" fill="${t.soft}"><tspan font-weight="800" fill="${t.ink}">${cnt[0]}</tspan> on both backends, <tspan font-weight="800" fill="${t.ink}">${cnt[1]}</tspan> on one, <tspan font-weight="800" fill="${t.ink}">${cnt[2]+cnt[3]}</tspan> to finish</text>${seg}</svg>`}
for(const p of['svg','canvas'])fs.mkdirSync(p,{recursive:true})
for(const[n,t]of[['dark',dark],['light',light]]){fs.writeFileSync(`svg/readme-${n}.svg`,card(t,true));fs.writeFileSync(`svg/strip-${n}.svg`,strip(t))}
const still=(title,s,w,h)=>page(title,{$preview:{width:w,height:h}},`<div style="width: ${w}px; height: ${h}px">${s.replace(/<(path|circle|rect)([^>]*)\/>/g,'<$1$2></$1>').replace(/<style>.*?<\/style>/,'')}</div>`,'class Component extends DCLogic { renderVals() { return {}; } }',s.includes('class="p"')?css.replace(/@media.*$/,'')+'\n':'')
const P='canvas/',files={'Main.dc.html':main,'DocsWidget.dc.html':widget,'ReadmeDark.dc.html':still('README card, dark',card(dark,true),880,440),'ReadmeLight.dc.html':still('README card, light',card(light,true),880,440),'Strip.dc.html':still('README strip',strip(light),880,90)}
for(const[k,v]of Object.entries(files))fs.writeFileSync(P+k,v)
const B={'Main.dc.html':{x:0,y:0,w:1440,h:1660,title:'Roadmap page',expand:'fill',is_interactive:true},'DocsWidget.dc.html':{x:1520,y:0,w:760,h:820,title:'Docs widget',is_interactive:true},'ReadmeDark.dc.html':{x:2360,y:0,w:880,h:440,title:'README card, dark'},'ReadmeLight.dc.html':{x:2360,y:520,w:880,h:440,title:'README card, light'},'Strip.dc.html':{x:2360,y:1040,w:880,h:90,title:'README strip'}}
fs.writeFileSync(P+'canvas.json',JSON.stringify({v:3,createdOnFiles:{v:1,at:new Date().toISOString().slice(0,19)+'Z'},title:'MolCrafts roadmap widget',launch:{view:'canvas'},pages:[],boards:B,order:Object.keys(B),notes:{},designSystems:[]},null,1))
// The map alone, as plain shapes and text: drag it into Figma to go on editing there.
for(const[n,t]of[['dark',dark],['light',light]])fs.writeFileSync(`svg/map-${n}.svg`,`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 760" width="900" height="760" font-family="Red Hat Display"><rect width="900" height="760" fill="${t.bg}"/>${petals(t,450,385,1,true).replace(/ class="p" style="[^"]*"/g,'')}</svg>`)
// The README part below the card: native HTML only. A chapter is one <details>; its petal is unrolled into a line of dots.
fs.mkdirSync('svg/chapters',{recursive:true})
const gh={dark:{...dark,hole:'#0D1117'},light:{...light,hole:'#FFFFFF'}}
const dot=(t,s,x,y,r)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${s===3?'none':t.dots[s]}"${s===3?` stroke="${t.line}" stroke-width="1.5"`:''}/>`
for(const[n,t]of Object.entries(gh)){
  for(const c of data){const w=c.items.length*13;fs.writeFileSync(`svg/chapters/${c.id}-${n}.svg`,`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} 14" width="${w}" height="14">${c.items.map((x,i)=>dot(t,x[1],6.5+i*13,7,4.6)).join('')}</svg>\n`)}
  for(const s of[0,1,2,3])fs.writeFileSync(`svg/chapters/state-${s}-${n}.svg`,`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14" width="14" height="14">${dot(t,s,7,7,5.2)}</svg>\n`)
}
const pic=(base,p,alt,w)=>`<picture><source media="(prefers-color-scheme: dark)" srcset="${base}${p}-dark.svg"><img src="${base}${p}-light.svg" alt="${esc(alt)}"${w?` width="${w}"`:''}></picture>`
const PAGE='https://molcrafts.github.io/Atomiverse/roadmap/'
const readme=base=>`<p align="center"><a href="${PAGE}">${pic(base,'readme',`Atomiverse roadmap: ${cnt[0]} of ${N} capabilities run on both CPU and CUDA`,'100%')}</a></p>

`+data.map(c=>{const by=s=>c.items.filter(x=>x[1]===s);return`<details>
<summary><b>${esc(c.name)}</b> &nbsp;<sub>${by(0).length} of ${c.items.length} on both backends</sub><br>${pic(base,'chapters/'+c.id,`${by(0).length} on both backends, ${by(1).length} on one, ${by(2).length} partial, ${by(3).length} not started`)}</summary>
<br>
${LAB.map((l,s)=>by(s).length?`<p>${pic(base,'chapters/state-'+s,'')} <b>${l}</b> <sub>${by(s).length}</sub></p>
<p>${by(s).map(x=>`<kbd>${esc(x[0])}</kbd>`).join(' ')}</p>`:'').filter(Boolean).join('\n')}
</details>`}).join('\n\n')+'\n'
fs.writeFileSync('README-example.md',readme('svg/'))
// The same README on the canvas, inside a GitHub-like page, to see the closed and open states.
{
  const t=gh.dark,row=c=>{const by=s=>c.items.filter(x=>x[1]===s);return`<details${c.id==='force-fields'?' open':''} style="padding: 9px 0; border-top: 1px solid #30363D"><summary style="cursor: pointer; line-height: 1.7"><b>${esc(c.name)}</b> &nbsp;<span style="font-size: 12px; color: #9DA7B3">${by(0).length} of ${c.items.length} on both backends</span><br><svg viewBox="0 0 ${c.items.length*13} 14" width="${c.items.length*13}" height="14" style="max-width: 100%" aria-hidden="true">${c.items.map((x,i)=>dot(t,x[1],6.5+i*13,7,4.6)).join('')}</svg></summary>${LAB.map((l,s)=>by(s).length?`<p style="margin: 14px 0 8px; display: flex; align-items: center; gap: 8px"><svg width="14" height="14" aria-hidden="true">${dot(t,s,7,7,5.2)}</svg><b>${l}</b><span style="font-size: 12px; color: #9DA7B3">${by(s).length}</span></p><p style="margin: 0; line-height: 1.9">${by(s).map(x=>`<kbd>${esc(x[0])}</kbd>`).join(' ')}</p>`:'').join('')}</details>`}
  const body=`<div style="width: 960px; box-sizing: border-box; padding: 32px 40px 40px; background: #0D1117; color: #E6EDF3; font: 16px/1.5 -apple-system, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif">${card(t,true).replace(/<style>.*?<\/style>/,'').replace('width="880" height="440"','style="display: block; width: 100%; height: auto; margin-bottom: 18px"')}${data.map(row).join('')}</div>`.replace(/<(path|circle|rect)([^>]*)\/>/g,'<$1$2></$1>')
  const kbd=`kbd{display:inline-block;padding:3px 6px;font:11px/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#E6EDF3;vertical-align:middle;background:#151B23;border:1px solid #3D444D;border-radius:6px;box-shadow:inset 0 -1px 0 #3D444D}\n${css.replace(/@media.*$/,'')}\n`
  fs.writeFileSync('canvas/ReadmeOnGitHub.dc.html',page('README on GitHub',{$preview:{width:960,height:1960}},body,'class Component extends DCLogic { renderVals() { return {}; } }',kbd))
  const i=JSON.parse(fs.readFileSync('canvas/canvas.json'));i.boards['ReadmeOnGitHub.dc.html']={x:3320,y:0,w:960,h:1960,title:'README on GitHub',is_interactive:true};i.order=Object.keys(i.boards);fs.writeFileSync('canvas/canvas.json',JSON.stringify(i,null,1)+'\n')
}
