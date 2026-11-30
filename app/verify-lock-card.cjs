/* node app/verify-lock-card.cjs [existing-loopback-url | --self] [screenshot-directory] */
const {chromium}=require(process.env.PLAYWRIGHT_RUNTIME||"playwright"), assert=require("node:assert/strict");
const fs=require("node:fs"), path=require("node:path"), {spawn}=require("node:child_process");
(async()=>{
 let url=process.argv[2]||"--self", server, browser;
 try {
  if(url==="--self"){
   server=spawn(process.env.TEST_PYTHON||"python",["-B","-u",path.join(__dirname,"server.py"),"--port","0"],{windowsHide:true,stdio:["ignore","pipe","inherit"]});
   url=await new Promise((resolve,reject)=>{
     const timeout=setTimeout(()=>reject(Error("Local server startup timeout")),8000);
     server.once("error",e=>{clearTimeout(timeout);reject(e)});
     server.stdout.on("data",b=>{const m=b.toString().match(/http:\/\/127\.0\.0\.1:\d+/);if(m){clearTimeout(timeout);resolve(m[0]);}});
   });
  }
  if(!["localhost","127.0.0.1"].includes(new URL(url).hostname))throw Error("Only loopback supported");
  browser=await chromium.launch({channel:"msedge",headless:true});
  const page=await browser.newPage({viewport:{width:1200,height:900},timezoneId:"America/Los_Angeles"});
  const errors=[],requests=[];
  page.on("pageerror",e=>errors.push(String(e)));page.on("request",r=>requests.push([r.method(),r.url()]));
  // Freeze before the Shanghai Monday 10:00 cut while the browser is in another time zone.
  await page.clock.install({time:new Date("2026-12-07T01:59:00Z")});
  await page.goto(url);await page.getByRole("link",{name:"上海 → 洛杉矶：提前两周锁舱"}).click();
  await page.locator("#week").waitFor();
  const value=id=>page.locator("#"+id).innerText(), fill=(id,v)=>page.locator("#"+id).fill(v);
  assert.equal(await page.locator("#decision").inputValue(),"2026-11-30");
  assert.equal(await value("week"),"2026-12-14 至 2026-12-20");
  await page.clock.setFixedTime(new Date("2026-12-07T02:00:00Z"));await page.reload();
  assert.equal(await page.locator("#decision").inputValue(),"2026-12-07");assert.equal(await value("week"),"2026-12-21 至 2026-12-27");
  assert.match(await value("major"),/^40 元/);assert.match(await value("resultTitle"),/临界价/);
  const loaded=requests.length;
  await page.click("#demoMode");assert.equal(await value("major"),"10,000 元");assert.match(await value("resultTitle"),/多付/);assert.ok(await page.locator("#offer").evaluate(e=>e.readOnly));
  await page.click("#localMode");assert.equal(await page.locator("#offer").inputValue(),"");assert.match(await value("resultTitle"),/临界价/);
  await fill("qty","500.5");await fill("waiting","40.01");await fill("offer","39.99");
  assert.equal(await value("major"),"10.01 元");assert.match(await value("resultTitle"),/少付/);
  await fill("offer","40.01");assert.equal(await value("major"),"0 元");assert.match(await value("resultTitle"),/相同/);
  await fill("qty","499.99");assert.equal(await value("major"),"—");await fill("qty","10000");
  await fill("waiting","");assert.equal(await value("major"),"—");await fill("waiting","40");
  await fill("offer","-2");assert.equal(await value("major"),"—");await fill("offer","41");
  await fill("decision","2026-12-08");assert.equal(await value("week"),"请选择一个周一");assert.equal(await value("major"),"—");await fill("decision","2026-12-07");
  await page.click("#demoMode");await page.click("#localMode");assert.equal(await page.locator("#offer").inputValue(),"41");assert.match(await value("resultMode"),/本人输入/);
  const dest=process.argv[3];if(dest){fs.mkdirSync(dest,{recursive:true});await page.screenshot({path:path.join(dest,"lock-card-desktop.png"),fullPage:true})}
  await page.setViewportSize({width:390,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  if(dest)await page.screenshot({path:path.join(dest,"lock-card-mobile.png"),fullPage:true});
  assert.equal(requests.length,loaded);assert.deepEqual(await page.evaluate(()=>[localStorage.length,sessionStorage.length]),[0,0]);
  await page.reload();assert.equal(await page.locator("#offer").inputValue(),"");assert.match(await value("resultTitle"),/临界价/);
  // Inject an isolated future record into this QA browser only. Nothing is written to registered/.
  const fixture={"2026-12-07":{start:"2026-12-21",end:"2026-12-27",series:"QA fixture",kind:"week_start_firm_spot_buy_offer",
    point:43.25,base:40,base_week:"2026-12-07",pct:8.125,registered:"2026-12-07T10:00:00+08:00",mae:.5,last_mae:.6,n:26}};
  await page.route("**/lock-card.html",async r=>{
   const resp=await r.fetch();const body=(await resp.text()).replace(/(<template id="weeklyRecords">)[\s\S]*?(<\/template>)/,
    (_,a,b)=>a+JSON.stringify(fixture)+b);
   await r.fulfill({response:resp,body});
  });
  await page.reload();assert.match(await value("marketStatus"),/43.25/);
  assert.match(await value("marketDetail"),/0.50.*0.60/);
  const withRecord=requests.length;
  await page.click("#adoptForecast");assert.equal(await page.locator("#waiting").inputValue(),"43.25");
  assert.match(await value("resultMode"),/当期登记预测/);
  await fill("decision","2026-12-14");assert.match(await value("marketStatus"),/待观测/);
  assert.equal(await page.locator("#waiting").inputValue(),"40");assert.ok(await page.locator("#adoptForecast").isHidden());
  assert.equal(requests.length,withRecord);
  await page.getByRole("link",{name:"查看上海订舱样本"}).click();assert.match(await page.locator("h1").innerText(),/上海样本与智利预测/);
  await page.getByRole("link",{name:"返回经营页"}).click();await page.locator("#controls").waitFor();
  assert.ok(requests.every(([method,u])=>method==="GET"&&new URL(u).origin===new URL(url).origin));assert.deepEqual(errors,[]);
  console.log("Verified Shanghai Monday cutoff, W+2 dates, scenario and local quotes, exact costs, blank and invalid input, privacy, mobile and existing views.");
 }finally{if(browser)await browser.close();if(server)server.kill();}
})().catch(e=>{console.error(e);process.exitCode=1});
