// Notebook screens: writing on the page, ticking, the ribbon, the lettering setting, and no loss of what is already written.
const { chromium } = require(require('child_process').execSync('npm root -g').toString().trim()+'/playwright');
const http=require('http'),fs=require('fs'),path=require('path');
const root=path.join(__dirname,'..','..');
const T={'.html':'text/html; charset=utf-8','.js':'text/javascript','.woff2':'font/woff2'};
const srv=http.createServer((q,r)=>{let f=decodeURIComponent(q.url.split('?')[0]);if(f.endsWith('/'))f+='index.html';const fp=path.join(root,f);
  if(!fp.startsWith(root)||!fs.existsSync(fp)){r.writeHead(404);return r.end();}r.writeHead(200,{'content-type':T[path.extname(fp)]||'image/png'});fs.createReadStream(fp).pipe(r);}).listen(8774);
const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m);if(!c)process.exitCode=1;};
const run=async(b,lang)=>{
  const ko=lang==='ko',ctx=await b.newContext({locale:ko?'ko-KR':'en-US',timezoneId:'Asia/Seoul',viewport:{width:393,height:852},serviceWorkers:'block'});
  const p=await ctx.newPage(),errs=[],out=[];p.on('pageerror',e=>errs.push(e.message));p.on('request',r=>{if(!r.url().startsWith('http://localhost'))out.push(r.url());});
  await p.clock.setFixedTime(new Date('2026-12-16T11:05:00+09:00'));
  const get=k=>p.evaluate(k=>JSON.parse(localStorage.getItem(WL.P+k)),k),url='http://localhost:8774/'+(ko?'':'en/index.html');
  const day=()=>get('days/2026-12-16'),say=(m)=>lang+': '+m;
  await p.goto(url+'#today');
  // write on an empty day, then fill it with the routine: the written line stays and nothing overlaps it
  await p.fill('#ab-t','<b>A</b> & "q"');await p.press('#ab-t','Enter');await p.waitForTimeout(200);
  let d=await day();ok(d.blocks.length===1&&d.blocks[0].s===690&&d.blocks[0].e===750&&d.blocks[0].title==='<b>A</b> & "q"',say('a line written on an empty day is saved for the next half hour'));
  ok(await p.$eval('.tl .pen',e=>e.textContent)==='<b>A</b> & "q"'&&await p.$eval('#ab-t',e=>e.value)==='',say('it shows as written and the line is empty again'));
  await p.click('[data-act="newDay"]');await p.waitForTimeout(200);d=await day();
  const mine=d.blocks.find(x=>x.title.startsWith('<b>'));ok(d.blocks.length>5&&mine&&!d.blocks.some(x=>x!==mine&&x.s<mine.e&&x.e>mine.s),say('the weekday routine goes around it'));
  // must-do line and memo save while typing
  await p.fill('#dgoal',ko?'제안서 끝내기':'Finish proposal');await p.waitForTimeout(700);ok((await day()).goal===(ko?'제안서 끝내기':'Finish proposal'),say('the must-do line is saved'));
  await p.fill('#memo-day','x\ny');await p.waitForTimeout(800);ok((await get('memos/d-2026-12-16')).text==='x\ny',say('the memo is saved'));
  // tick: stroke and mark, second tap takes it back
  await p.locator('[data-act="block"]').first().click();await p.waitForTimeout(100);ok((await day()).blocks.filter(x=>x.done).length===1&&await p.locator('.tl.done .box svg').first().isVisible(),say('a tick is saved and drawn'));
  await p.locator('[data-act="block"]').first().click();ok((await day()).blocks.every(x=>!x.done),say('a second tap takes it back'));
  // a half-written line survives another tap; a new item stops at the next one
  await p.fill('#ab-t','half');await p.waitForTimeout(1700);await p.locator('[data-act="block"]').first().click();ok(await p.$eval('#ab-t',e=>e.value)==='half',say('a half-written line survives a tick'));
  await p.evaluate(()=>{const e=document.getElementById('ab-s');e.value='08:30';e.dispatchEvent(new Event('input',{bubbles:true}));});ok(await p.$eval('.ts span',e=>e.textContent)==='08:30',say('the chosen time is shown'));
  await p.press('#ab-t','Enter');await p.waitForTimeout(200);d=await day();const h=d.blocks.find(x=>x.title==='half');ok(h&&h.s===510&&h.e===540,say('a new item ends where the next one starts'));
  // ribbon from another screen
  await p.goto(url+'#week');await p.click('[data-act="newWeek"]');await p.waitForTimeout(150);
  const f=p.locator('form[data-draftkey="rk-4"]');await f.locator('input[name=t]').fill('fri');await f.locator('select').selectOption('1');await f.locator('button').click();await p.waitForTimeout(200);
  const w=await get('weeks/2026-W51');ok(w.roles[1].rocks.length===1&&w.roles[1].rocks[0].day===4,say('a task written on Friday lands on Friday under its role'));
  await p.locator('[data-act="rock"]').first().click();ok((await get('weeks/2026-W51')).roles[1].rocks[0].done,say('and can be ticked'));
  await p.click('[data-act="wmode"][data-v="role"]');ok(await p.locator('.role').count()===6,say('by role shows the six roles'));await p.reload();ok(await p.locator('.role').count()===6,say('and the choice is kept'));
  await p.click('.ribbon');await p.waitForTimeout(150);ok(await p.evaluate(()=>location.hash)==='#today',say('the ribbon goes to today'));
  // month: first tap picks the day, second opens it
  await p.goto(url+'#calendar');await p.click('[data-act="cmode"][data-v="month"]');await p.click('.mc[data-v="2026-12-24"]');ok(await p.locator('.mc.sel').getAttribute('data-v')==='2026-12-24',say('a day can be picked in the month'));
  await p.click('.mc[data-v="2026-12-24"]');ok(await p.locator('#ab-t').count()===1,say('a second tap opens that day'));
  // lettering
  await p.goto(url+'#goals');await p.evaluate(()=>document.fonts.ready);await p.click('[data-act="hand"][data-v="0"]');
  const ff=()=>p.evaluate(()=>getComputedStyle(document.documentElement).getPropertyValue('--f-pen'));ok(!/WL Pen/.test(await ff()),say('plain letters turn handwriting off'));
  await p.reload();ok(!/WL Pen/.test(await ff()),say('and stay off after a restart'));await p.click('[data-act="hand"][data-v="1"]');ok(/WL Pen/.test(await ff()),say('handwriting comes back'));
  ok(await p.evaluate(()=>document.fonts.load('20px "WL Pen"','가').then(x=>x.length===1)),say('the bundled handwriting font loads'));
  ok(!out.length,say('nothing is loaded from other servers '+out.slice(0,2)));ok(!errs.length,say('no page errors '+errs.slice(0,2)));
  await ctx.close();};
(async()=>{const b=await chromium.launch();await Promise.all(['ko','en'].map(l=>run(b,l)));await b.close();srv.close();})();
