const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
(async()=>{
 for(const file of ['frontend/index.html','frontend/static/index.html']){
  const src=readFileSync(file,'utf8');
  const start=src.indexOf('function localVoice('), end=src.indexOf('// Prepara somente a fala',start);
  const spoken=[], warnings=[];
  const synth={getVoices:()=>[{name:'Female',lang:'en-US',localService:true},{name:'Male',lang:'en-US',localService:true}],speak:u=>{spoken.push(u.voice.name);u.onend()}};
  const sandbox={dualMode:true,voiceGeneration:1,window:{speechSynthesis:synth},speechLanguage:x=>x,SpeechSynthesisUtterance:function(text){this.text=text},add:x=>warnings.push(x),t:x=>x,setState:()=>{},settleVoice:null,localFaceTimer:null,clearInterval:()=>{},setFacialEnergy:()=>{},digitalAvatarSpeaking:()=>{},avatar:{classList:{remove:()=>{}}}};
  vm.createContext(sandbox);vm.runInContext(src.slice(start,end),sandbox);
  await sandbox.localVoice('hello','Ashley','en-US');
  await sandbox.localVoice('hello','Ashen','en-US');
  assert.deepEqual(spoken,['Female','Male']);
  synth.getVoices=()=>[{name:'Female',lang:'en-US',localService:true}];
  await sandbox.localVoice('hello','Ashen','en-US');
  assert.deepEqual(spoken,['Female','Male']);
  assert.equal(warnings.at(-1),'voiceUnavailable');
  assert(!src.includes('Para enviar um arquivo, volte à conversa individual.'));
  console.log('PASS:',file,'fallback não troca identidade; anexo disponível em dupla');
 }
 const src=readFileSync('frontend/index.html','utf8');
 assert(src.includes('const persona=conversationKey();'));
 assert(src.includes('tool_context:typeof dualToolContext'));
 assert(!src.includes("if(!dualMode&&mode&&"));
 console.log('PASS: ferramentas e contexto de resultados compartilhados');
})().catch(e=>{console.error(e);process.exitCode=1});
