// Synthetic review state. No external pages or application code.
const fs=require('node:fs'),http=require('node:http'),path=require('node:path')
const {pathToFileURL}=require('node:url'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const html='<!doctype html><meta charset="utf-8"><h1>Review</h1><p></p><button>Mark reviewed</button><output></output>'
async function serve(){
 const s=http.createServer((req,res)=>{res.writeHead(200,{'Content-Type':'text/html'});res.end(html)})
 await new Promise(resolve=>s.listen(0,'127.0.0.1',resolve))
 return s
}
async function run(){
 const servers=await Promise.all([serve(),serve()])
 const browser=await chromium.launch({channel:'chrome',headless:true})
 const file=n=>pathToFileURL(path.resolve(n+'.html')).href
 const [a,b]=servers.map(s=>'http://127.0.0.1:'+s.address().port+'/')
 const records=[]
 try{
  for(const f of ['one','two'])fs.writeFileSync(f+'.html',html)
  const long='q'.repeat(80)
  for(const [label,u,v,name,other,id,expect] of [
   ['same URL',a,a,'doc.pdf','doc.pdf','1',true],
   ['different path',a+'a',a+'b','doc.pdf','doc.pdf','1',true],
   ['different port',a,b,'doc.pdf','doc.pdf','1',false],
   ['different document',a,a,'doc.pdf','other.pdf','1',false],
   ['different row',a,a,'doc.pdf','doc.pdf','2',false],
   ['long prefix',a,a,long+'1.pdf',long+'2.pdf','1',true],
   ['case of extension',a,a,'doc.PDF','doc.pdf','1',true],
   ['same local file',file('one'),file('one'),'doc.pdf','doc.pdf','1',null],
   ['different local file',file('one'),file('two'),'doc.pdf','doc.pdf','1',null]]){
   const ctx=await browser.newContext()
   const page=await ctx.newPage()
   async function load(url,doc,key,title){
    await page.goto(url)
    return page.evaluate(({doc,key,title})=>{
     document.querySelector('p').textContent=title
     const name='fixture:'+doc.replace(/\.pdf$/i,'').slice(0,80)
     const render=()=>{
      const mark=JSON.parse(localStorage.getItem(name)||'{}')[key]
      document.querySelector('output').textContent=mark?'reviewed':'pending'
      return Boolean(mark)
     }
     document.querySelector('button').onclick=()=>{localStorage.setItem(name,JSON.stringify({[key]:true}));render()}
     return render()
    },{doc,key,title})
   }
   assert.equal(await load(u,name,'1','alpha'),false)
   await page.getByRole('button').click()
   assert.equal(await page.locator('output').textContent(),'reviewed')
   const read=await load(v,other,id,'beta')
   records.push({label,read,text:await page.locator('p').textContent(),display:await page.locator('output').textContent()})
   if(expect!==null)assert.equal(read,expect)
   await ctx.close()
  }
 }finally{
  fs.mkdirSync('observed',{recursive:true})
  fs.writeFileSync('observed/review.json',JSON.stringify({browser:browser.version(),records},null,2))
  await browser.close()
  servers.forEach(s=>s.close())
 }
}
run().catch(e=>{console.error(e);process.exit(1)})
