// Synthetic public fixture. Controlled local sockets, no external traffic or imported donor code.
const fs=require('node:fs'), assert=require('node:assert/strict')
const {WebSocketServer}=require('ws')
const {chromium}=require('playwright-core')
async function run(){
 const wss=new WebSocketServer({host:'127.0.0.1',port:0})
 await new Promise(resolve=>wss.once('listening',resolve))
 const url='ws://127.0.0.1:'+wss.address().port
 const browser=await chromium.launch({channel:'chrome',headless:true})
 const out=[]
 try{
  fs.mkdirSync('observed',{recursive:true})
  const page=await browser.newPage({viewport:{width:720,height:280}})
  await page.setContent(`<!doctype html><meta charset="utf-8"><style>
   body{font:18px system-ui;color:#172734;background:#f8fafc;padding:22px}
   h1{font-size:22px;margin:0 0 16px} section{display:flex;gap:14px} article{background:white;border:1px solid #d2dbe4;border-radius:12px;padding:18px;flex:1}
   strong{display:block;font-size:23px;margin-top:8px} [data-state=working]{color:#1454c3}
   [data-state=offline]{color:#9e2626} small{display:block;margin-top:18px;color:#51667a}
   </style><h1>Reconnection experiment</h1><section><article>Activity label<strong></strong></article><article>Avatar activity<strong></strong></article><article>Delivered items<strong></strong></article></section><small></small>`)
  await page.evaluate(url=>{
    let socket,seq=0,seen,wait,live,connected,items,kind,terminal,present
    window.historyLog=[]
    window.reset=(name,hasPanel)=>{seen=wait=live=connected=false;items=new Set();kind=name;terminal=hasPanel;present=true}
    function paint(event){
      const label=!present?'absent':terminal&&!connected?'offline':!seen?'unknown':wait?'idle':'working'
      const values=[label,live?'active':'at rest',String(items.size)]
      document.querySelectorAll('strong').forEach((el,i)=>{
        el.parentElement.hidden=i<2&&!present
        el.textContent=values[i];el.dataset.state=values[i]
      })
      document.querySelector('small').textContent=kind+' / '+event
      const display=[...document.querySelectorAll('strong')].filter(e=>e.getClientRects().length).map(e=>e.innerText)
      window.observation={seq:++seq,label,live,items:items.size,event,connected,seen,present,kind,display}
      window.historyLog.push(window.observation)
    }
    window.join=()=>{
      socket=new WebSocket(url)
      socket.onopen=()=>{connected=true;paint('open')}
      socket.onclose=()=>{connected=false;paint('close')}
      socket.onmessage=({data})=>{
        if(data.startsWith('[')){
          present=JSON.parse(data).includes(7)
          wait=false;live=false
          if(!present)seen=false
        }
        if(data==='removed'){present=seen=live=wait=false}
        if(present&&(data==='active'||data==='waiting')){seen=true;wait=data==='waiting';live=!wait}
        if(data.startsWith('receipt:'))items.add(data.slice(8))
        paint(data)
      }
    }
  },url)
  let seq=0
  async function observe(event){
    await page.waitForFunction(([n,e])=>window.observation?.seq===n&&window.observation.event===e,[++seq,event],{timeout:4000})
    const reading=await page.evaluate(()=>window.observation)
    assert.deepEqual(reading.display,reading.present?[reading.label,reading.live?'active':'at rest',String(reading.items)]:[String(reading.items)])
    return reading
  }
  async function join(){
    const connected=new Promise(resolve=>wss.once('connection',resolve))
    await page.evaluate(()=>window.join())
    const socket=await connected
    await observe('open')
    return socket
  }
  for(const [name,before,after,terminal,expect,ids=[7]] of [
    ['No activity recorded',null,null,true,'unknown'],
    ['Prior work, silent replay','active',null,true,'working'],
    ['Earlier waiting, silent replay','waiting',null,true,'working'],
    ['Explicit waiting','active','waiting',true,'idle'],
    ['Explicit activity','active','active',true,'working'],
    ['Explicit removal after snapshot','active','removed',true,'absent'],
    ['No terminal panel','active',null,false,'working'],
    ['Missing from empty snapshot','active',null,true,'absent',[]],
    ['Different agent in snapshot','active',null,true,'absent',[8]],
    ['Same agent among others','active',null,true,'working',[8,7]]
  ]){
    await page.evaluate(([n,t])=>window.reset(n,t),[name,terminal])
    let socket=await join()
    async function send(event){socket.send(event);return observe(event)}
    if(before)await send(before)
    socket.terminate()
    const disconnected=await observe('close')
    assert.equal(disconnected.label,terminal?'offline':'working')
    socket=await join()
    const snapshot=await send(JSON.stringify(ids))
    assert.equal(snapshot.present,ids.includes(7))
    let last=snapshot
    if(after)last=await send(after)
    assert.equal(last.label,expect)
    assert.equal(last.live,after==='active')
    assert.equal(last.items,0)
    await page.screenshot({path:'observed/case-'+out.length+'.png'})
    const delivered=await send('receipt:A')
    assert.equal(delivered.items,1);assert.equal(delivered.label,last.label)
    const repeated=await send('receipt:A')
    const another=await send('receipt:B')
    assert.equal(repeated.items,1);assert.equal(another.items,2)
    out.push({name,disconnected,snapshot,last,delivered,repeated,another})
    socket.close();await observe('close')
  }
  const history=await page.evaluate(()=>window.historyLog)
  assert.equal(history.length,seq)
  fs.writeFileSync('observed/observations.json',JSON.stringify({chrome:browser.version(),out,history},null,2))
 }finally{await browser.close();wss.close()}
}
run().catch(e=>{console.error(e);process.exit(1)})

