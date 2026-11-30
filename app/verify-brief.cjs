/* Optional: exercise the English executive brief as a downloaded local file. */
const {chromium}=require(process.env.PLAYWRIGHT_RUNTIME||"playwright");
const {pathToFileURL}=require("node:url"),path=require("node:path"),assert=require("node:assert/strict");
(async()=>{
 const browser=await chromium.launch({channel:"msedge",headless:true});
 try{
  const p=await browser.newPage({viewport:{width:390,height:844}}), requests=[],errors=[];
  p.on("request",r=>requests.push(r.url()));p.on("pageerror",e=>errors.push(String(e)));
  await p.goto(pathToFileURL(path.join(__dirname,"../docs/index.html")).href);
  if(process.argv[2]){
   await p.setViewportSize({width:1120,height:890});
   await p.screenshot({path:process.argv[2],fullPage:true});
   await p.setViewportSize({width:390,height:844});
  }
  const cost=()=>p.locator("#cost").innerText();
  assert.match(await cost(),/10,000.00 extra/);
  await p.fill("#qty","500.50");await p.fill("#wait","40.01");await p.fill("#offer","39.99");
  assert.match(await cost(),/saves CNY 10.01/);
  await p.fill("#wait","39.99");assert.match(await cost(),/same freight cost/);
  await p.fill("#qty","");assert.match(await cost(),/positive values/);
  assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  assert.equal(requests.every(u=>u.startsWith("file:")),true);assert.deepEqual(errors,[]);
  console.log("Verified file:// executive brief, exact cost, ties, blank input, no network requests and mobile width.");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
