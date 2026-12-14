// Standalone state identity experiment. No upstream files.
import {createElement as h, useState, version} from 'react'
import {createRoot} from 'react-dom/client'
const rows={A:{name:'A',kind:'literal',value:'copper'},B:{name:'B',kind:'reference',value:'item.code'}}
function Editor({row}) {
    const [mode,choose]=useState(row.kind)
    const display=mode===row.kind?row.value:''
    return h('section',{'data-mode':mode},
        h('h2',null,'Record '+row.name),
        h('button',{id:'direct',onClick:()=>choose('literal')},'Literal'),
        h('button',{id:'bound',onClick:()=>choose('reference')},'Reference'),
        h('p',null,'Selected mode: '+mode),
        h('input',{readOnly:true,value:display,'aria-label':'Displayed value'}),
        h('p',null,'Stored value: ',h('output',null,row.value)))
}
function Fixture(){
    const [id,select]=useState('A')
    const keyed=location.hash==='#keyed'
    return h('main',null,h('h1',null,'Selection continuity'),
        h('p',null,'React '+version+' / '+(keyed?'per-record key':'shared position')),
        ...['A','B','close'].map(x=>h('button',{key:x,id:x,onClick:()=>select(x)},x)),
        rows[id]?h(Editor,{row:rows[id],key:keyed?id:'shared'}):null)
}
createRoot(document.querySelector('div')).render(h(Fixture))
