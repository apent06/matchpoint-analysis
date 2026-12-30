'use strict';
const $ = id => document.getElementById(id);
const set = (id,value) => { $(id).textContent = value ?? '—'; };
const percent = val => val == null ? '—' : (val*100).toFixed(2)+'%';
let appStatus=null, revision=0, analyzing=false;
const listRequests={p1:0,p2:0}, timers={};
let historyQuestions=[], turn=0;
function updateSubmit(){
 const ready=$('p1').value && $('p2').value;
 $('submit').disabled=analyzing || !ready;
 $('question').readOnly=analyzing;
 $('clear').disabled=analyzing || !historyQuestions.length;
 document.querySelectorAll('[data-q]').forEach(button=>button.disabled=$('submit').disabled);
 const names=['p1','p2'].map(id=>$(id).selectedOptions[0]?.textContent.split(' · ')[0]);
 set('match-title',ready?names.join(' vs '):'Choose two players');
 set('greeting',ready?'Hi! I can compare '+names[0]+' and '+names[1]+'. What would you like to know?':'Choose two players and ask me about their matchup.');
 set('setup-summary',[$('tour').value||'Match setup',$('surface').value,$('as-of').value].filter(Boolean).join(' · '));
}
function expandSetup(open){
 $('toggle-setup').setAttribute('aria-expanded',String(open));
 set('edit-label',open?'Done':'Edit matchup');
}
$('toggle-setup').addEventListener('click',()=>expandSetup($('toggle-setup').getAttribute('aria-expanded')!=='true'));
$('analysis-form').addEventListener('invalid',()=>expandSetup(true),true);
function resetResults(){
 revision++;
 historyQuestions=[];
 $('thread').querySelectorAll('.turn').forEach(el=>el.remove());
 $('initial').hidden=false;
 $('question').value='';
 $('question').placeholder='Message MatchPoint…';
 $('stats-link').hidden=true;
 set('analysis-mode',appStatus?.llm_configured?'OpenAI · Questions and match evidence go to OpenAI':'Offline · Uses match records and model estimates');
 updateSubmit();
 $('loading').hidden=$('output').hidden=$('error').hidden=true;
}
async function api(path,opts={}) {
 if(typeof window.matchpointDemo==='function')return window.matchpointDemo(path,opts);
 const r=await fetch(path,opts); let d;
 try{d=await r.json();}catch{throw Error('Server returned an unexpected response.');}
 if(!r.ok){throw Error(typeof d.detail==='string'?d.detail:JSON.stringify(d.detail??'Request failed.'));}
 return d;
}
async function players(input,select,autoIndex=0,delay=0) {
 const request=++listRequests[select], el=$(select);
 const params=new URLSearchParams({limit:60,q:$(input).value.trim()});
 if($('tour').value)params.set('tour',$('tour').value);
 el.replaceChildren(new Option('Searching…',''));
 updateSubmit();
 clearTimeout(timers[select]);
 if(delay){
  timers[select]=setTimeout(()=>players(input,select,autoIndex),delay);
  return;
 }
 let d;
 try{d=await api('/api/players?'+params);}
 catch(err){
  if(request===listRequests[select]){
   el.replaceChildren(new Option('Search unavailable',''));
   showError(err.message);
  }
  return;
 }
 if(request!==listRequests[select])return;
 el.replaceChildren();
 if(!d.players.length){const opt=document.createElement('option');opt.textContent='No players found';opt.value='';el.append(opt);return;}
 for(const p of d.players){
  const opt=new Option(p.name+(p.tour?' · '+p.tour:''),p.id);
  opt.dataset.tour=p.tour||'';
  el.append(opt);
 }
 el.selectedIndex=params.get('q')?0:Math.min(autoIndex,el.length-1);
 updateSubmit();
}
function showError(message){set('error',message);$('error').hidden=false;}
function record(r){return r&&r.matches? r.wins+'–'+r.losses+' ('+r.win_rate_pct+'%)':'No matches';}
function row(label,a,b){
 const tr=document.createElement('tr');
 [label,a??'—',b??'—'].forEach(x=>{const td=document.createElement('td');td.textContent=x;tr.append(td);});
 $('comparison').append(tr);
}
function appendTurn(question,d){
 const old=$('answer-text');
 if(old)old.removeAttribute('id');
 $('thread').querySelectorAll('.turn .followup').forEach(button=>button.remove());
 const block=document.createElement('article');
 block.className='turn';
 const prompt=document.createElement('div');
 prompt.className='prompt';
 prompt.textContent=question;
 const meta=document.createElement('div');
 meta.className='reply-label';
 meta.textContent=(d.synthetic?'MatchPoint · Fictional demo':'MatchPoint')+' · '+d.surface+' · Before '+d.as_of;
 const answer=document.createElement('div');
 answer.id='answer-text';
 answer.className='answer-text';
 block.append(prompt,meta,answer);
 const prefix='turn-'+(++turn)+'-';
 const linked=new Set();
 for(const token of d.answer.split(/(\[E\d+\])/g)){
  const id=token.slice(1,-1);
  if(!/^\[E\d+\]$/.test(token)){
   answer.append(document.createTextNode(token));
   continue;
  }
  const source=d.sources.find(s=>s.id===id);
  if(!source)continue;
  const link=document.createElement('a');
  link.className='citation';
  link.textContent=token;
  link.title=source.title;
  link.href='#'+prefix+id;
  if(!linked.has(id)){
   const details=document.createElement('details');
   details.id=prefix+id;
   details.className='turn-source';
   details.hidden=true;
   const summary=document.createElement('summary');
   summary.textContent=source.title;
   const body=document.createElement('p');
   body.textContent=source.text;
   details.append(summary,body);
   block.append(details);
   linked.add(id);
  }
  link.addEventListener('click',event=>{
   event.preventDefault();
   const target=$(prefix+id);
   target.hidden=false;
   target.open=true;
   target.scrollIntoView({block:'nearest'});
  });
  answer.append(link);
 }
 if(d.followup){
   const next=document.createElement('button');
   next.type='button';
   next.className='followup';
   next.textContent='Ask next · '+d.followup;
   next.addEventListener('click',()=>{
     if($('submit').disabled)return;
     $('question').value=d.followup;
     $('analysis-form').requestSubmit();
   });
   block.append(next);
 }
 $('thread').append(block);
 historyQuestions.push(question);
 historyQuestions=historyQuestions.slice(-8);
 if($('thread').querySelectorAll('.turn').length>30)$('thread').querySelector('.turn').remove();
 $('thread').scrollTop=block.offsetTop;
}
function render(d,question){
 renderScouting(d); const [a,b]=d.players;
 $('initial').hidden=true;$('loading').hidden=true;$('output').hidden=false;
 set('surface-label',d.surface);set('name1',a.name);set('name2',b.name);
 set('col1',a.name);set('col2',b.name);
 const p=d.prediction;
 set('prob1',p?percent(p.probability_p1):'—');set('prob2',p?percent(p.probability_p2):'—');
 $('bar1').style.width=p?100*p.probability_p1+'%':'0%';$('bar2').style.width=p?100*p.probability_p2+'%':'0%';
 set('method',p?p.method.replace('Existing calibrated','Calibrated'):'Prediction unavailable');set('confidence',p?'Confidence: '+p.confidence:'');
 set('prediction-note',p?[p.explanation_note,...p.warnings].join(' '):'The predictor did not return a valid probability for this matchup.');
 $('comparison').replaceChildren();
 const f=d.form.p1,g=d.form.p2,h=d.head_to_head;
 row('Last 10 matches',record(f.last_10),record(g.last_10));
 row('Season',record(f.season),record(g.season));
 row(d.surface+' history',record(f.surface_history),record(g.surface_history));
 const wins=n=>n+(n===1?' win':' wins');
 row('Head-to-head',wins(h.overall.p1_wins),wins(h.overall.p2_wins));
 row('Last recorded match',f.latest_match,g.latest_match);
 set('analysis-mode',d.followup && appStatus.local_suggestions?'Offline · Records and model estimates · Qwen suggests questions':
      d.analysis_mode==='offline evidence summary'?'Offline · Based on local records':d.analysis_mode);
 $('surface').value=d.surface;
 $('stats-link').hidden=false;
 appendTurn(question,d);
 $('warnings').hidden=!d.warnings.length;set('warnings',d.warnings.join('\n'));
 set('source-count',d.sources.length+' sources');set('retrieval-method',d.retrieval_methods.length?'Retrieval: '+d.retrieval_methods.join(' · '):'No methodology documents matched the question.');
 $('sources').replaceChildren();
 for(const s of d.sources){
   const det=document.createElement('details');det.id='source-'+s.id;
   const summary=document.createElement('summary');summary.textContent=s.id+' · '+s.title;
   const text=document.createElement('p');text.textContent=s.text;
   const meta=document.createElement('small');meta.textContent=s.kind+(s.data.retrieval?' · '+s.data.retrieval:'');
   det.append(summary,text,meta);$('sources').append(det);
 }
 set('tools',d.tool_trace.map(t=>t.origin+' → '+t.tool+'  '+(t.source_ids.join(', ')||'(no match)')+(t.cached?' [cached]':'')).join('\n')+'\n\n'+d.latency_ms+' ms');
}
$('analysis-form').addEventListener('input',event=>{
 if(event.target.id==='surface'){
  revision++;
  updateSubmit();
  $('stats-link').hidden=$('output').hidden=$('error').hidden=$('loading').hidden=true;
  $('initial').hidden=historyQuestions.length>0;
 }else resetResults();
});
$('clear').addEventListener('click',()=>{resetResults();$('question').focus();});
$('question').addEventListener('keydown',event=>{
 if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing){
  event.preventDefault();
  if(!$('submit').disabled)$('analysis-form').requestSubmit();
 }
});
$('query1').addEventListener('input',()=>players('query1','p1',0,180));
$('query2').addEventListener('input',()=>players('query2','p2',1,180));
$('tour').addEventListener('change',()=>{
 $('query1').value=$('query2').value='';
 players('query1','p1');
 players('query2','p2',1);
});
document.querySelectorAll('[data-q]').forEach(b=>b.addEventListener('click',()=>{
 $('question').value=b.dataset.q;
 $('analysis-form').requestSubmit();
}));
$('analysis-form').addEventListener('submit',async e=>{
 e.preventDefault();$('error').hidden=true;
 if($('submit').disabled)return;
 if($('p1').value===$('p2').value){expandSetup(true);showError('Choose two different players.');return;}
 const tours=['p1','p2'].map(id=>$(id).selectedOptions[0].dataset.tour);
 if(tours.every(Boolean)&&tours[0]!==tours[1]){expandSetup(true);showError('Choose two players from the same tour.');return;}
 const question=$('question').value.trim();
 if(question.length<2){showError('Enter a question about this matchup.');return;}
 const request=++revision;
 analyzing=true;updateSubmit();$('loading').hidden=false;
 try{
 const d=await api('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({p1:$('p1').value,p2:$('p2').value,surface:$('surface').value,as_of:$('as-of').value,question,history:historyQuestions})});
  if(request!==revision)return;
  render(d,question);
  expandSetup(false);
  $('question').value='';
  $('question').placeholder='Ask a follow-up…';
  if(window.matchMedia('(max-width:780px)').matches)$('chat').scrollIntoView({block:'start'});
  else $('question').focus({preventScroll:true});
 }catch(err){
  if(request===revision){showError(err.message);$('loading').hidden=true;}
 }
 finally{analyzing=false;updateSubmit();}
});
(async()=>{try{
 appStatus=await api('/api/status');set('mode-pill',(appStatus.synthetic?(appStatus.data_mode==='connected'?'Synthetic':'Synthetic demo'):'Local data')+' · '+(appStatus.llm_configured?'LLM configured':appStatus.local_suggestions?'Offline + Qwen':'Offline'));
 set('data-note',appStatus.synthetic?'Tennis chatbot demo with fictional players.':'Tennis chatbot with historical match results.');
 $('data-note').textContent += ' ' + appStatus.matches.toLocaleString() + ' matches · ' + appStatus.players.toLocaleString() + ' player records.';
 set('data-date',appStatus.latest_match);
 $('as-of').value=appStatus.reference_date||new Date().toISOString().slice(0,10);
 $('tour-filter').hidden=(appStatus.tours||[]).length<2;
 if(appStatus.data_mode==='connected') $('as-of').max=appStatus.today;
 resetResults();
 await Promise.all([players('query1','p1'),players('query2','p2',1)]);
 if(appStatus.data_mode==='demo') $('p2').value='demo-02';
 }catch(err){showError(err.message);set('mode-pill','Data unavailable');}})();
function renderScouting(d) {
 const form = $('streaks');
 form.replaceChildren();
 for (const player of [d.form.p1,d.form.p2]) {
   const panel=document.createElement('div');
   panel.textContent=player.player.name;
   const strip=document.createElement('div');
   strip.className='streak';
   if (!player.recent_results.length) strip.textContent='No previous results';
   for (const game of player.recent_results) {
     const item=document.createElement('span');
     item.textContent=game.outcome;
     item.title=game.date+' · '+game.surface;
     if(game.outcome==='W') item.className='win';
     strip.append(item);
   }
   panel.append(strip);
   form.append(panel);
 }
 const comparison=d.court_comparison;
 $('courts').hidden=!comparison;
 if(!comparison) return;
 set('court-caption',d.players[0].name+' win probability · '+(comparison.favorite_changes?'The favorite changes across courts.':'Same date and player order.'));
 const target=$('court-rows');
 target.replaceChildren();
 for(const result of comparison.courts){
   const line=document.createElement('div');
   line.className='court-row';
   const track=document.createElement('div');
   const value=document.createElement('strong');
   value.textContent=percent(result.p1);
   if(result.p1!==null){
     track.className='court-track';
     const bar=document.createElement('div');
     bar.style.width=(result.p1*100)+'%';
     track.append(bar);
   }else track.textContent='Unavailable';
   line.append(result.court,track,value);
   target.append(line);
   const note=document.createElement('small');
   note.className='muted';
   note.textContent=result.error || (result.confidence==='demo only'?'': [result.confidence,...result.warnings].join(' · '));
   if(note.textContent) target.append(note);
 }
}
