// Offline DOM tests. No network or Gemini call; unsafe content must stay literal.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
class Element{
 constructor(tag='div'){this.tag=tag;this.children=[];this.dataset={};this.listeners={};this.value='';this.hidden=false;this._text=''}
 set textContent(v){this._text=String(v);this.children=[]}get textContent(){return this._text+this.children.map(c=>c.textContent).join('')}
 append(...nodes){this.children.push(...nodes)}replaceChildren(...nodes){this.children=nodes;this._text=''}
 setAttribute(){}focus(){}addEventListener(type,fn){this.listeners[type]=fn}
}
const elems={};for(const id of ['snf-chat-root','snf-chat-panel','snf-chat-launch','snf-chat-input','snf-chat-send','snf-chat-messages','snf-chat-status','snf-chat-close','snf-chat-form'])elems[id]=new Element();
elems['snf-chat-root'].dataset={meal:'a'.repeat(32),revision:'rev'};elems['snf-chat-panel'].hidden=true;
let responseMessages=[];
const sandbox=vm.createContext({document:{getElementById:id=>elems[id],createElement:tag=>new Element(tag)},sessionStorage:{getItem:()=>null,setItem(){},removeItem(){}},AbortController,setTimeout:()=>1,clearTimeout(){},fetch:async()=>({ok:true,json:async()=>({revision:'rev',configured:true,messages:responseMessages})})});
const source=fs.readFileSync('smartnutrifit/static/chatbot.js','utf8');vm.runInContext(source,sandbox);
const nodes=(el,tag)=>[...(el.tag===tag?[el]:[]),...el.children.flatMap(c=>nodes(c,tag))];
async function render(text,role='assistant'){responseMessages=[{role,text}];elems['snf-chat-panel'].hidden=true;await elems['snf-chat-launch'].listeners.click();return elems['snf-chat-messages'].children[0].children[1]}
(async()=>{
 let x=await render('# Titre\n\nBonjour **protéines** et *fibres*.\nDeuxième ligne.\n\nAutre paragraphe.');assert.equal(nodes(x,'h1')[0].textContent,'Titre');assert.equal(nodes(x,'strong')[0].textContent,'protéines');assert.equal(nodes(x,'em')[0].textContent,'fibres');assert.equal(nodes(x,'p').length,2);assert.equal(nodes(x,'br').length,1);
 x=await render('- Fruits\n- Légumes\n  - Brocoli\n  - Carotte\n\n1. Petit déjeuner\n2. Déjeuner');assert.equal(nodes(x,'ul').length,2);assert.equal(nodes(x,'ol').length,1);assert.equal(nodes(x,'li').length,6);
 x=await render('**Gras et *italique*** puis *italique et **gras***.');assert.equal(nodes(x,'strong').length,2);assert.equal(nodes(x,'em').length,2);assert(!x.textContent.includes('*'));
 x=await render('`<script>alert(1)</script>`\n\n```html\n<img src=x onerror=alert(1)>\n```');assert.equal(nodes(x,'code').length,2);assert.equal(nodes(x,'pre').length,1);assert.equal(nodes(x,'script').length,0);assert.equal(nodes(x,'img').length,0);
 const attacks=['<img src=x onerror=alert(1)>','<svg onload=alert(1)>','<script>alert(1)</script>','[clic](javascript:alert(1))','![image](data:text/html,x)','**<iframe srcdoc="evil">**','&lt;script&gt;alert(1)&lt;/script&gt;'];
 for(const payload of attacks){x=await render(payload);for(const tag of ['script','img','iframe','svg','a','style'])assert.equal(nodes(x,tag).length,0);assert(x.textContent.includes(payload.replaceAll('**','')))}
 x=await render('**texte utilisateur** <script>evil()</script>','user');assert.equal(nodes(x,'strong').length,0);assert.equal(x.textContent,'**texte utilisateur** <script>evil()</script>');
 x=await render('\\*littéral\\* et **incomplet');assert.equal(nodes(x,'em').length,0);assert(x.textContent.includes('*littéral*'));assert(x.textContent.includes('**incomplet'));
 x=await render('## Un titre\r\n\r\nTexte\r\nSuite');assert.equal(nodes(x,'h2')[0].textContent,'Un titre');assert.equal(nodes(x,'br').length,1);
 assert(!source.includes('innerHTML'));assert(!source.includes('insertAdjacentHTML'));assert(!source.includes('eval('));
 console.log('PASS: headings, bold/italic/nesting, paragraphs, line breaks, nested lists, code, escapes, malformed Markdown, literal user messages, HTML/XSS inertness.');
})().catch(e=>{console.error(e);process.exitCode=1});
