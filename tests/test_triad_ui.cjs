const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
(async()=>{
 for(const file of ['frontend/index.html','frontend/static/index.html']){
  const src=readFileSync(file,'utf8');
  const start=src.indexOf('async function dualChat(');
  const end=src.indexOf('// Só emite um alerta',start);
  const requests=[], spoken=[], messages=[];
  const sandbox={
    i18n:{language:'es-ES'}, voiceGeneration:2, dualSession:null, dualContext:[],
    dualMode:true, $:()=>({checked:true}), add:x=>messages.push(x), stop:()=>{},
    jsonFetch:async(path,req)=>{requests.push({path,body:JSON.parse(req.body)});return {
      session_id:'session-test', language:'es-ES',
      turns:[{agent:'Ashley',text:'Hola.',language:'es-ES'},{agent:'Ashen',text:'Una idea.',language:'es-ES'}]
    }},
    speak:async(...args)=>spoken.push(args)
  };
  vm.createContext(sandbox); vm.runInContext(src.slice(start,end),sandbox);
  await sandbox.dualChat('Buenos días');
  await Promise.resolve(); await Promise.resolve();
  assert.equal(requests[0].body.language,'es-ES');
  assert.equal(spoken.length,2);
  assert.equal(spoken[0][2],'es-ES');
  assert.equal(spoken[1][2],'es-ES');
  assert.equal(spoken[0][3],'Ashley');
  assert.equal(spoken[1][3],'Ashen');
  assert.equal(sandbox.dualSession,'session-test');
  console.log('PASS:',file,'idioma, vozes, sessão e falas');
 }
})().catch(e=>{console.error(e);process.exitCode=1});
