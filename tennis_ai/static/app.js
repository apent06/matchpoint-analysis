'use strict';
const $ = id => document.getElementById(id);
const set = (id,value) => { $(id).textContent = value ?? '—'; };
const percent = val => val == null ? '—' : Number(val*100).toFixed(1)+'%';
let appStatus=null, listRequests={p1:0,p2:0};
async function api(path,opts={}) {
 const r=await fetch(path,opts); let d;
 try{d=await r.json();}catch{throw Error('Server returned an unexpected response.');}
 if(!r.ok){throw Error(typeof d.detail==='string'?d.detail:JSON.stringify(d.detail??'Request failed.'));}
 return d;
}
async function players(input,select,autoIndex=0) {
 const request=++listRequests[select], prev=$(select).value;
 const d=await api('/api/players?limit=60&q='+encodeURIComponent($(input).value));
 if(request!==listRequests[select])return;
 const el=$(select);el.replaceChildren();
 if(!d.players.length){const opt=document.createElement('option');opt.textContent='No players found';opt.value='';el.append(opt);return;}
 for(const p of d.players){const opt=document.createElement('option');opt.value=p.id;opt.textContent=p.name+(p.tour?' · '+p.tour:'');el.append(opt);}
 if(d.players.some(p=>p.id===prev))el.value=prev;
 else el.selectedIndex=$(input).value.trim()?0:Math.min(autoIndex,el.length-1);
}
function showError(message){set('error',message);$('error').hidden=false;}
function record(r){return r&&r.matches? r.wins+'–'+r.losses+' ('+r.win_rate_pct+'%)':'No matches';}
function row(label,a,b){
 const tr=document.createElement('tr');
 [label,a??'—',b??'—'].forEach(x=>{const td=document.createElement('td');td.textContent=x;tr.append(td);});
 $('comparison').append(tr);
}
function render(d){
 renderScouting(d); const [a,b]=d.players;
 $('initial').hidden=true;$('loading').hidden=true;$('output').hidden=false;
 set('surface-label',d.surface);set('name1',a.name);set('name2',b.name);
 set('col1',a.name);set('col2',b.name);
 const p=d.prediction;
 set('prob1',p?percent(p.probability_p1):'—');set('prob2',p?percent(p.probability_p2):'—');
 $('bar1').style.width=p?100*p.probability_p1+'%':'0%';$('bar2').style.width=p?100*p.probability_p2+'%':'0%';
 set('method',p?p.method:'Prediction unavailable');set('confidence',p?'Confidence: '+p.confidence:'');
 set('prediction-note',p?[p.explanation_note,...p.warnings].join(' '):'The predictor did not return a valid probability for this matchup.');
 $('comparison').replaceChildren();
 const f=d.form.p1,g=d.form.p2,h=d.head_to_head;
 row('Last 10 matches',record(f.last_10),record(g.last_10));
 row('Season',record(f.season),record(g.season));
 row(d.surface+' history',record(f.surface_history),record(g.surface_history));
 row('Head-to-head',h.overall.p1_wins+' wins',h.overall.p2_wins+' wins');
 row('Last recorded match',f.latest_match,g.latest_match);
 set('analysis-mode',d.analysis_mode);
 const answer=$('answer-text');answer.replaceChildren();
 for(const token of d.answer.split(/(\[E\d+\])/g)){
   if(/^\[E\d+\]$/.test(token)){const link=document.createElement('a');link.className='citation';link.textContent=token;link.href='#source-'+token.slice(1,-1);link.addEventListener('click',()=>{const target=$(link.hash.slice(1));if(target)target.open=true;});answer.append(link);}
   else answer.append(document.createTextNode(token));
 }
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
let timer1,timer2;
$('query1').addEventListener('input',()=>{clearTimeout(timer1);timer1=setTimeout(()=>players('query1','p1').catch(e=>showError(e.message)),180)});
$('query2').addEventListener('input',()=>{clearTimeout(timer2);timer2=setTimeout(()=>players('query2','p2',1).catch(e=>showError(e.message)),180)});
document.querySelectorAll('[data-q]').forEach(b=>b.addEventListener('click',()=>{$('question').value=b.dataset.q;$('question').focus()}));
$('analysis-form').addEventListener('submit',async e=>{
 e.preventDefault();$('error').hidden=true;
 if($('p1').value===$('p2').value){showError('Choose two different players.');return;}
 $('submit').disabled=true;$('initial').hidden=true;$('output').hidden=true;$('loading').hidden=false;
 try{
  const d=await api('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({p1:$('p1').value,p2:$('p2').value,surface:$('surface').value,as_of:$('as-of').value,question:$('question').value})});
  render(d);
 }catch(err){showError(err.message);$('loading').hidden=true;$('initial').hidden=false;}
 finally{$('submit').disabled=false;}
});
(async()=>{try{
 appStatus=await api('/api/status');set('mode-pill',(appStatus.synthetic?(appStatus.data_mode==='connected'?'Synthetic':'Synthetic demo'):'Local data')+' · '+(appStatus.llm_configured?'LLM configured':'Offline'));
 set('data-note',appStatus.synthetic?'This dataset contains fictional player matchups, not actual ATP/WTA records.':'Ask questions backed by your local match database and trained predictor.');
 $('data-note').textContent += ' ' + appStatus.matches.toLocaleString() + ' matches · ' + appStatus.players.toLocaleString() + ' player records.';
 set('data-date',appStatus.latest_match);
 $('as-of').value=appStatus.reference_date||new Date().toISOString().slice(0,10);
 if(appStatus.data_mode==='connected') $('as-of').max=new Date().toISOString().slice(0,10);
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
