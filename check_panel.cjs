const fs=require('node:fs'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
async function run(){
    fs.mkdirSync('observed',{recursive:true})
    fs.writeFileSync('sample.html','<!doctype html><meta charset="utf-8"><style>body{background:#eef1f4;color:#123;font:17px sans-serif}main{margin:28px}button,input{font:inherit;margin-right:10px;padding:8px}section{border-left:4px solid teal;padding:6px 24px;margin-top:18px;background:white}</style><div></div><script src="panel.js"></script>')
    const browser=await chromium.launch({channel:'chrome',headless:true})
    try{
        const page=await browser.newPage({viewport:{width:640,height:490}})
        const log={browser:browser.version(),versions:{},cases:[]}
        for(const p of ['react','react-dom','esbuild','playwright-core'])log.versions[p]=require(p+'/package.json').version
        const url=pathToFileURL(path.resolve('sample.html')).href
        const errors=[]
        page.on('pageerror',e=>errors.push(String(e)))
        for(const keyed of [false,true]){
            await page.goto('about:blank')
            await page.goto(url+(keyed?'#keyed':''))
            for(const step of ['A','B','close','B','direct','bound','A']){
                await page.locator('#'+step).click()
                if(step==='close'){await page.locator('section').waitFor({state:'detached'});continue}
                const row=await page.locator('section').evaluate(s=>({heading:s.querySelector('h2').innerText,mode:s.dataset.mode,display:s.querySelector('input').value,stored:s.querySelector('output').value}))
                log.cases.push({keyed,step,...row})
                await page.screenshot({path:'observed/'+log.cases.length+'.png'})
            }
        }
        fs.writeFileSync('observed/results.json',JSON.stringify({...log,errors},null,2))
        assert.deepEqual(errors,[])
        assert.deepEqual(log.cases.map(x=>x.display),['copper','','item.code','','item.code','','copper','item.code','item.code','','item.code','copper'])
        assert.deepEqual(log.cases.map(x=>x.stored),Array(2).fill(['copper','item.code','item.code','item.code','item.code','copper']).flat())
        assert.equal(log.versions.react,'19.2.8')
    }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
