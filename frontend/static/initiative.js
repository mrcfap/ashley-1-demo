(() => {
 const panel=document.getElementById('initiativePanel');
 if(!panel)return;
 const status=document.getElementById('initiativeStatus'), base='/api/v1/iniciativa', suggestions='/api/v1/engines/v96';
 const el=id=>document.getElementById(id);
 let busy=false;
 async function request(path,body,method=body===undefined?'GET':'POST'){
  const token=sessionStorage.getItem('ashley_token')||localStorage.getItem('ashley_token');
  if(!token)throw Error('Entre na conta para acessar os registros.');
  const r=await fetch(path,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(25000)});
  const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Solicitação indisponível (HTTP '+r.status+').');return d;
 }
 const date=x=>x&&Number.isFinite(Date.parse(x))?new Date(x).toLocaleString('pt-BR'):'';
 const states={pendente:'Pendente',resolvido:'Concluído',pending:'Aguardando revisão',approved_for_manual_action:'Aprovada para ação manual',rejected:'Rejeitada'};
 function button(label,fn){const b=document.createElement('button');b.className='action';b.type='button';b.textContent=label;b.onclick=()=>run(fn);return b;}
 function list(id,rows,empty,render){
  const target=el(id);target.replaceChildren();
  if(!rows.length){const li=document.createElement('li');li.textContent=empty;target.append(li);return;}
  for(const row of rows){const li=document.createElement('li');render(li,row);target.append(li);}
 }
 function line(li,text,tag='p'){if(!text)return;const p=document.createElement(tag);p.textContent=text;li.append(p);}
 function state(li,row,category){const current=row.status||'pendente';line(li,(states[current]||current)+' · '+date(row.created||row.criado_em));
  const next=current==='resolvido'?'pendente':'resolvido';li.append(button(next==='resolvido'?'Concluir':'Reabrir',async()=>{await request(base+'/'+category+'/'+encodeURIComponent(row.id),{status:next},'PATCH');await refresh();}));}
 async function refresh(){
  const d=await request(base+'/resumo');const c=d.contagem;
  el('initiativeCount').textContent=(c.turnos_abertos+c.alertas_abertos+c.sugestoes_pendentes)+' pendentes';
  list('shiftList',d.turnos,'Nenhuma passagem registrada.',(li,row)=>{line(li,row.resumo,'strong');line(li,row.pendencias?'Pendências: '+row.pendencias:'');state(li,row,'turnos');});
  list('alertList',d.alertas,'Nenhum alerta registrado.',(li,row)=>{line(li,row.titulo+' · prioridade '+row.prioridade+'/5','strong');line(li,row.descricao);state(li,row,'alertas');});
  list('suggestionList',d.sugestoes,'Nenhuma sugestão registrada.',(li,row)=>{line(li,row.suggested_action,'strong');line(li,row.context);line(li,(states[row.status]||row.status)+' · '+date(row.created));if(row.status==='pending'){for(const approved of [true,false])li.append(button(approved?'Aprovar para ação manual':'Rejeitar',async()=>{if(!confirm(approved?'Aprovar somente para ação manual?':'Rejeitar sugestão?'))return;await request(suggestions+'/proposals/'+encodeURIComponent(row.id)+'/review?approved='+approved,{});await refresh();}));}});
  status.textContent='Registros atualizados · '+(d.armazenamento==='postgresql'?'armazenamento persistente':'armazenamento local');
 }
 async function run(fn){if(busy)return;busy=true;status.textContent='Processando…';try{await fn()}catch(e){status.textContent=e.message}finally{busy=false}}
 function bind(id,path,encode=x=>x){const form=el(id);form.onsubmit=e=>{e.preventDefault();run(async()=>{await request(path,encode(Object.fromEntries(new FormData(form))));form.reset();try{await refresh();status.textContent='Registro salvo. '+status.textContent;}catch(e){status.textContent='Registro salvo; atualização da lista indisponível.';}})}}
 bind('shiftEntry',base+'/turnos');bind('alertEntry',base+'/alertas',x=>({...x,prioridade:Number(x.prioridade)}));bind('suggestionEntry',suggestions+'/proactive/trigger',x=>({data:{...x,consent:x.consent==='on'}}));
 el('initiativeRefresh').onclick=()=>run(refresh);panel.addEventListener('toggle',()=>{if(panel.open)run(refresh)});
})();
