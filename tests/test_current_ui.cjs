const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const src=readFileSync('frontend/index.html','utf8');
const make=tag=>({tag, children:[], appendChild(child){this.children.push(child)}});
const sandbox={URL, document:{createElement:make}};
vm.createContext(sandbox);
vm.runInContext(src.slice(src.indexOf('function renderAttachment('),src.indexOf('function addArtifact(')),sandbox);
const container=make('div');
sandbox.renderAttachment(container,{webSources:[
 {url:'https://www.espn.com/match',titulo:'ESPN',kind:'scoreboard'},
 {url:'https://ge.globo.com/jogo',titulo:'ge',kind:'search_index'},
 {url:'javascript:alert(1)',titulo:'unsafe'},
 {url:'https://fake@ge.globo.com/',titulo:'unsafe'},
 {url:'not a URL'}
]});
const links=container.children.filter(x=>x.tag==='a');
assert.equal(links.length,2);
assert.equal(links[0].rel,'noopener noreferrer');
assert.equal(links[1].textContent,'ge (índice de busca)');
assert.ok(src.includes('webSources:Array.isArray(data.web_sources)'));
assert.ok(src.includes('data.speech_text||ans'));
console.log('PASS: current source links, index label, unsafe links rejected, short speech.');
