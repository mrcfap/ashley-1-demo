// Tests of actual frontend handlers, with a fake DOM/network and simulated camera.
const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const src=readFileSync('frontend/index.html','utf8');
const slice=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)));
const elements=new Map();
const $=id=>{
 if(!elements.has(id)){
  const classes=new Set();
  elements.set(id,{value:'',hidden:false,textContent:'',files:[],classList:{
   add:x=>classes.add(x),remove:x=>classes.delete(x),contains:x=>classes.has(x)},
   removeAttribute(){},focus(){},click(){}});
 }
 return elements.get(id);
};
let cameraStopped=0, requests=[], artifacts=[];
const blob=new Blob(['mock pixels'],{type:'image/png'});
class TestFile extends Blob{constructor(parts,name,opts){super(parts,opts);this.name=name;}}
const sandbox={
 $, URL, Blob, File:TestFile, FormData, console, setTimeout, window:{addEventListener(){}},
 navigator:{mediaDevices:{getUserMedia:async()=>({getTracks:()=>[{stop:()=>cameraStopped++}]})}},
 fetch:async()=>({blob:async()=>blob}), cameraFrame:()=> 'data:image/jpeg;base64,AA==',
 conversationKey:()=>sandbox.visiblePersona, visiblePersona:'Ashley', busy:false, dualMode:false,
 selectedFile:null, modalMode:null, rec:null, USER_ID:1, t:x=>x, i18n:{language:'pt-BR'},
 add:()=>{}, setState:()=>{}, speak:()=>{}, renderFile:()=>{}, urlOf:d=>d.url, answerOf:d=>d.analise,
 postJSON:async(path,data)=>{requests.push([path,data]);return {url:'/gerados/1/nova.png',arquivo:'nova.png'}},
 jsonFetch:async(path,options)=>{requests.push([path,options]);return sandbox.result},
 fetchArtifact:async()=>blob,addArtifact:(...args)=>artifacts.push(args),
 result:{acao:'analisar',analise:'Descrição de teste'}
};
vm.createContext(sandbox);
vm.runInContext(slice('const visualContext={};','let visiblePersona=')+
 slice('function openModal(mode){','// A câmera abre')+
 slice('async function runCreation(mode,prompt,options={}){','function postJSON(')+
 slice("$('cancelModal').onclick=closeCreationModal;","// Sessão de voz contínua"),sandbox);
(async()=>{
 const photo=new TestFile(['pixels'],'Pitu.png',{type:'image/png'});
 sandbox.photo=photo;
 vm.runInContext("openModal('image')",sandbox);
 assert.equal($('imageTools').hidden,false);
 $('imageFile').files=[photo];$('imageFile').onchange({target:$('imageFile')});
 assert.equal($('imageSourcePreview').hidden,false);
 $('modalPrompt').value='diga o que acha da imagem';await $('runModal').onclick();
 assert.equal(requests.at(-1)[0],'/imagem/processar');
 assert.equal(requests.at(-1)[1].body.get('prompt'),'diga o que acha da imagem');
 assert.equal(artifacts.at(-1)[0],'Descrição de teste');
 assert.equal(vm.runInContext("contextPhoto('melhore esta foto').name",sandbox),'Pitu.png');
 sandbox.result={acao:'editar',url:'/gerados/1/editada.png',arquivo:'editada.png'};
 vm.runInContext("openModal('image')",sandbox);$('modalPrompt').value='melhore esta imagem que enviei';
 await $('runModal').onclick();
 assert.equal(requests.at(-1)[0],'/imagem/processar');
 assert.ok(artifacts.at(-1)[2].originalPreview);
 assert.equal(vm.runInContext("contextPhoto('original').name",sandbox),'Pitu.png');
 sandbox.visiblePersona='Ashen';
 assert.equal(vm.runInContext("contextPhoto('essa foto')",sandbox),undefined);
 vm.runInContext("openModal('image')",sandbox);$('modalPrompt').value='melhore esta foto';
 const count=requests.length;await $('runModal').onclick();assert.equal(requests.length,count);
 await $('imageCamera').onclick();assert.equal($('imageCameraVideo').hidden,false);
 $('modalPrompt').value='melhore';
 await $('runModal').onclick();assert.equal(cameraStopped,1);
 assert.equal(requests.at(-1)[0],'/imagem/processar');
 assert.equal(requests.at(-1)[1].body.get('prompt'),'melhore');
 assert.equal(vm.runInContext("contextPhoto('original').name",sandbox),'foto-camera.jpg');
 vm.runInContext("openModal('image')",sandbox);
 $('modalPrompt').value='melhore';await $('runModal').onclick();
 assert.equal(requests.at(-1)[0],'/imagem/processar');
 $('cancelModal').onclick();assert.equal($('imageSourcePreview').hidden,true);
 vm.runInContext("openModal('image')",sandbox);$('modalPrompt').value='gere uma paisagem';
 await $('runModal').onclick();assert.equal(requests.at(-1)[0],'/imagem/gerar');
 console.log('PASS: upload, analysis, edit, original reference, persona isolation, missing source, simulated camera, cancel, new generation');
})().catch(err=>{console.error(err);process.exitCode=1});
