// Synthetic DOM/fetch tests. No browser, server, network or real credentials.
const assert=require('assert'),fs=require('fs'),vm=require('vm');
class Element{constructor(){this.dataset={};this.listeners={};this.children=[];this.value='';this.hidden=false;this.disabled=false;this.textContent=''}addEventListener(t,f){this.listeners[t]=f}setAttribute(){}focus(){}append(...x){this.children.push(...x)}replaceChildren(){this.children=[]}}
const ids={};for(const id of ['snf-chat-root','snf-chat-panel','snf-chat-launch','snf-chat-input','snf-chat-send','snf-chat-messages','snf-chat-status','snf-chat-close','snf-chat-form'])ids[id]=new Element();
ids['snf-chat-root'].dataset={meal:'a'.repeat(32),revision:'revision1'};
const timers=new Map(),durations=[];let timerId=0,calls=[],transport;
const ctx=vm.createContext({document:{getElementById:id=>ids[id],createElement:()=>new Element()},sessionStorage:{getItem:()=>null,setItem(){},removeItem(){}},AbortController,Error,encodeURIComponent,
setTimeout:(fn,ms)=>{durations.push(ms);timers.set(++timerId,fn);return timerId},clearTimeout:id=>timers.delete(id),fetch:(url,options)=>{calls.push({url,options});return transport(url,options)}});
vm.runInContext(fs.readFileSync('smartnutrifit/static/chatbot.js','utf8'),ctx);
const submit=()=>ids['snf-chat-form'].listeners.submit({preventDefault(){}});
const data={revision:'revision1',configured:true,messages:[{role:'user',text:'Question1'},{role:'assistant',text:'Réponse1'}]};
(async()=>{
 transport=async()=>({ok:true,json:async()=>data});ids['snf-chat-input'].value='Question1';await submit();assert.equal(ids['snf-chat-input'].value,'');assert.equal(ids['snf-chat-send'].disabled,false);
 transport=async()=>({ok:false,json:async()=>({error:{code:'provider_timeout',message:'Délai simulé'}})});ids['snf-chat-input'].value='Question2';await submit();assert.equal(ids['snf-chat-input'].value,'Question2');assert.equal(ids['snf-chat-send'].disabled,false);assert.equal(calls.length,2);assert.equal(ids['snf-chat-status'].textContent,'Délai simulé');
 let finish;transport=()=>new Promise(resolve=>finish=resolve);const pending=submit();assert.equal(ids['snf-chat-send'].disabled,true);await submit();assert.equal(calls.length,3);finish({ok:true,json:async()=>data});await pending;assert.equal(ids['snf-chat-send'].disabled,false);assert.equal(ids['snf-chat-input'].value,'');
 transport=(url,options)=>new Promise((resolve,reject)=>options.signal.addEventListener('abort',()=>{const e=new Error('synthetic abort');e.name='AbortError';reject(e)}));ids['snf-chat-input'].value='Question conservée';const aborted=submit();for(const fn of [...timers.values()])fn();await aborted;assert.equal(ids['snf-chat-send'].disabled,false);assert.equal(ids['snf-chat-input'].value,'Question conservée');assert(ids['snf-chat-status'].textContent.includes('délai du navigateur'));assert.equal(timers.size,0);
 transport=async()=>({ok:true,json:async()=>data});ids['snf-chat-launch'].listeners.click();await ids['snf-chat-launch'].listeners.click();assert.equal(durations[durations.length-1],20000);assert(durations.slice(0,4).every(v=>v===120000));assert.equal(timers.size,0);
 console.log('PASS: successive sends; 90-second backend-compatible 120-second browser budget; failure retains input; no automatic retry; concurrent submit blocked; browser abort releases UI; 20-second GET budget; timers cleared.');
})().catch(e=>{console.error(e);process.exitCode=1});
