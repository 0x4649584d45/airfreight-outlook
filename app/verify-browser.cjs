/* Optional browser QA with a locally installed Playwright and Edge.
   node app/verify-browser.cjs http://127.0.0.1:8765 [screenshot-directory] */
const {chromium}=require(process.env.PLAYWRIGHT_RUNTIME||"playwright");
const fs=require("node:fs"), path=require("node:path"), strict=require("node:assert/strict");
(async()=>{
 let url=process.argv[2]||"http://127.0.0.1:8765", server;
 const dest=process.argv[3];
 if(url==="--self"){
  server=require("node:child_process").spawn(process.env.TEST_PYTHON||"python",["-B","-u",path.join(__dirname,"server.py"),"--port","0"],{windowsHide:true,stdio:["ignore","pipe","inherit"]});
  process.on("exit",()=>server.kill());
  url=await new Promise((ok,fail)=>{const t=setTimeout(()=>fail(Error("Local service startup timed out")),8000);
    server.once("error",err=>{clearTimeout(t);fail(err)});server.stdout.on("data",buf=>{const m=buf.toString().match(/http:\/\/127\.0\.0\.1:\d+/);if(m){clearTimeout(t);ok(m[0])}})});
 }
 if(!["127.0.0.1","localhost"].includes(new URL(url).hostname))throw Error("Use a loopback test server.");
 const web=await chromium.launch({channel:"msedge",headless:true});
 try {
  const p=await web.newPage({viewport:{width:1190,height:900}}),errors=[],net=[];
  p.on("pageerror",x=>errors.push(String(x)));
  p.on("request",r=>net.push([r.method(),r.url()]));
  await p.goto(url);await p.locator(".hero h2").first().waitFor();
  const content=p.locator("#content"), headline=p.locator(".hero h2").first();
  const snap=await (await p.request.get(url+"/api/outlook")).json();
  await p.selectOption("#route","CN"); strict.match(await headline.innerText(),/中国.*11 月/);
  await p.selectOption("#route","HKG");strict.match(await headline.innerText(),/12 月/);
  if(snap.magnitude){
    const r=snap.magnitude.record,percent=(r.change_pct>0?"+":"")+Number(r.change_pct).toFixed(2)+"%";
    strict.match(await headline.innerText(),/含费收益估计/);
    strict.ok((await headline.innerText()).includes(Number(r.point_usd_per_kg).toFixed(2)));
    strict.ok((await content.innerText()).includes(percent));
    strict.ok((await content.innerText()).includes("沿用最近"));
    strict.ok((await content.innerText()).includes("经营预算先参考最近公布的 "+Number(r.benchmark_usd_per_kg).toFixed(2)));
    strict.ok((await content.innerText()).includes("历史误差"));
    await p.locator("summary").filter({hasText:"11 月 23 日的涨跌判断"}).click();
    strict.ok((await content.innerText()).includes("按 2% 阈值"));
    await p.locator("summary").filter({hasText:"11 月 23 日的涨跌判断"}).click();
  }
  strict.match(await content.innerText(),/7.15/);
  if(dest){fs.mkdirSync(dest,{recursive:true});await p.screenshot({path:path.join(dest,snap.magnitude?"hong-kong-magnitude.png":"hong-kong.png"),fullPage:true})}
  await p.selectOption("#horizon","4w");strict.match(await headline.innerText(),/四周方向待研究/);
  await p.selectOption("#route","PVG");strict.match(await headline.innerText(),/两周方向待研究/);
  strict.match(await content.innerText(),/BAI84/);
  await p.click("#researchTab");strict.match(await content.innerText(),/海关运保杂费/);
  await p.selectOption("#scenario","committed");await p.selectOption("#risk","0.5");
  strict.match(await headline.innerText(),/按信号/);strict.match(await content.innerText(),/0.0119/);
  if(dest)await p.screenshot({path:path.join(dest,"strategy-comparison.png"),fullPage:true});
  await p.selectOption("#scenario","uncertain");strict.match(await content.innerText(),/0.0000/);
  await p.getByText(/查看全部 24 个月与复现方法/).click();
  strict.match(await content.innerText(),/2023-02-28/);
  await p.setViewportSize({width:390,height:844});
  strict.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  strict.deepEqual(errors,[]);
  strict.equal(net.every(([method,u])=>method==="GET"&&new URL(u).origin===new URL(url).origin),true);
  strict.equal(snap.replay.period.n,24);
  strict.equal((await p.request.post(url+"/api/outlook",{data:{}})).ok(),false);
  strict.equal((await p.request.get(url+"/.git")).status(),404);
  for(const route of ["/route-study.html","/lock-card.html","/docs/HKG_CASE.md","/decision/README.md","/outlook/",
    ...(snap.magnitude?["/magnitude/result.json","/magnitude/README.md","/docs/MAGNITUDE_SOURCES.md","/regional/README.md","/regional/result.json"]:[])]){
    strict.equal((await p.request.get(url+route)).status(),200,route);
  }
  console.log(JSON.stringify({verified:["CN registered call","HK forward call","PVG/HKG weekly gaps","scenario and risk reversal","24-month detail","mobile overflow","same-origin read-only interaction","snapshot API","unknown path denied",...(snap.magnitude?["HK point forecast and signed change"]:[])],pageErrors:errors,uiRequests:net.length}));
 }finally{await web.close();if(server)server.kill()}
})().catch(e=>{console.error(e);process.exitCode=1});
