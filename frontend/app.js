const API = '';
const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const state = { project: null, tab: 'overview', filter: 'all', brief: '', events: [] };
const demoText = 'Build a modern e-commerce website for our local clothing store. It should have product pages, a shopping cart, and online payments. Customers can browse products and place orders. The admin should manage inventory. We need it quickly, ideally before our next launch. I will provide product photos and descriptions. The site must work on mobile.';
const mobileDemoText = 'Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports. Supervisors should review each report. It must work offline in areas with poor network coverage. Send a notification when a report is approved. We need an Android release for the first pilot next quarter.';

function escapeHtml(value='') { return String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function storageGet(key){try{return localStorage.getItem(key);}catch{return null;}}
function storageSet(key,value){try{localStorage.setItem(key,value);return true;}catch{return false;}}
function storageRemove(key){try{localStorage.removeItem(key);}catch{}}
function toast(message) { const el=$('#toast'); el.textContent=message; el.classList.add('show'); setTimeout(()=>el.classList.remove('show'),2600); }
function loading(show,title='Reading the request…',subtitle='Checking evidence and unresolved decisions') { $('#loading-title').textContent=title; $('#loading-subtitle').textContent=subtitle; $('#loading-overlay').classList.toggle('hidden',!show); }
function fmtStatus(status) { return status==='confirmed'?'Confirmed':status==='unclear'?'Unclear':'Missing'; }
function badge(status) { return `<span class="status-badge ${status}">${status==='missing'?'TO CONFIRM':status.toUpperCase()}</span>`; }
function countStatus() { const req=state.project?.state.requirements||[]; return {total:req.length,confirmed:req.filter(r=>r.status==='confirmed').length,unclear:req.filter(r=>r.status==='unclear').length,missing:req.filter(r=>r.status==='missing').length}; }
async function api(path, options={}) { const res=await fetch(`${API}/api${path}`,{headers:{'Content-Type':'application/json'},...options}); let data; try{data=await res.json()}catch{data={detail:'Unexpected server response'}} if(!res.ok)throw new Error(data.detail||`Request failed (${res.status})`); return data; }

function rememberRecentProject(projectId){
  try{
    const current=JSON.parse(storageGet('clarifypath-recent-projects')||'[]');
    const ids=[projectId,...current.filter(id=>id!==projectId)].slice(0,10);
    storageSet('clarifypath-recent-projects',JSON.stringify(ids));
  }catch{storageSet('clarifypath-recent-projects',JSON.stringify([projectId]));}
}
async function refreshProjectSwitcher(selectedId=''){
  const select=$('#project-switcher'); if(!select)return;
  let ids=[];
  try{ids=JSON.parse(storageGet('clarifypath-recent-projects')||'[]');if(!Array.isArray(ids))ids=[];}catch{ids=[];}
  const unique=[...new Set(ids.filter(id=>typeof id==='string'&&id.length<80))].slice(0,10);
  const resolved=await Promise.all(unique.map(async id=>{try{return await api(`/projects/${encodeURIComponent(id)}`);}catch{return null;}}));
  const projects=resolved.filter(Boolean);
  const validIds=projects.map(project=>project.id);
  storageSet('clarifypath-recent-projects',JSON.stringify(validIds));
  select.replaceChildren(new Option('Recent projects',''));
  projects.forEach(project=>{
    const open=(project.state?.requirements||[]).filter(req=>req.status!=='confirmed').length;
    const option=new Option(`${project.title} · ${open} open`,project.id);
    select.add(option);
  });
  select.hidden=projects.length===0;
  select.value=projects.some(project=>project.id===selectedId)?selectedId:'';
}
async function openRecentProject(projectId){
  if(!projectId)return;
  const select=$('#project-switcher');select.disabled=true;
  try{const project=await api(`/projects/${encodeURIComponent(projectId)}`);state.tab='overview';showDashboard(project);}
  catch(error){toast(`Could not open project: ${error.message}`);await refreshProjectSwitcher(state.project?.id||'');}
  finally{select.disabled=false;}
}

function showDashboard(project) {
  state.project=project; $('#intro-page').classList.add('hidden'); $('#dashboard-page').classList.remove('hidden');
  storageSet('clarifypath-project-id',project.id); rememberRecentProject(project.id); refreshProjectSwitcher(project.id); renderAll(); switchTab(state.tab||'overview');
}
function renderAll() {
  const p=state.project; if(!p)return; const st=p.state; const counts=countStatus();
  $('#project-heading').textContent=p.title; $('#project-subheading').textContent=`${st.template_label} · Request analysed and mapped into a discovery workspace`;
  $('#breadcrumb-current').textContent='Overview'; $('#revision-pill').textContent=`REVISION ${String(st.revision_count||1).padStart(2,'0')}`;
  $('#metric-total').textContent=counts.total; $('#metric-confirmed').textContent=counts.confirmed; $('#metric-unclear').textContent=counts.unclear; $('#metric-missing').textContent=counts.missing;
  $('#nav-requirement-count').textContent=counts.total; $('#nav-question-count').textContent=st.questions.length; $('#tab-req-count').textContent=counts.total; $('#tab-question-count').textContent=st.questions.length;
  renderSnapshot(); renderQuestions(); renderRequirements(); renderCalibration(); renderGraph(); renderBrief().catch(err=>{console.error("Brief refresh failed",err);$('#brief-save-indicator').textContent="UNAVAILABLE";}); renderHistory();
  $('#revise-text').value=p.request_text;
}
function renderSnapshot(){
  const c=countStatus(),total=Math.max(c.total,1); $('#health-bar').innerHTML=`<span class="health-confirmed" style="width:${c.confirmed/total*100}%"></span><span class="health-unclear" style="width:${c.unclear/total*100}%"></span><span class="health-missing" style="width:${c.missing/total*100}%"></span>`;
  $('#health-legend').innerHTML=`<span><i class="legend-dot" style="background:#52c99a"></i>${c.confirmed} confirmed</span><span><i class="legend-dot" style="background:#f0b968"></i>${c.unclear} unclear</span><span><i class="legend-dot" style="background:#9d8ae4"></i>${c.missing} missing</span>`;
  const relevant=state.project.state.requirements.filter(r=>r.status!=='confirmed').slice(0,4);
  $('#snapshot-list').innerHTML=relevant.length?relevant.map(r=>`<div class="snapshot-item">${badge(r.status)}<strong>${escapeHtml(r.statement)}</strong><small>${escapeHtml(r.category.replaceAll('_',' '))}</small></div>`).join(''):`<div class="snapshot-item"><span class="status-badge confirmed">ALL CLEAR</span><strong>No unresolved items are currently open.</strong></div>`;
  const q=state.project.state.questions[0];
  $('#next-priority').textContent=q?(q.score>=.75?'HIGH PRIORITY':'NEXT TO CLARIFY'):'NO OPEN QUESTION';
  $('#next-question-content').innerHTML=q?`<span class="question-id">${q.requirement_id} · PRIORITY ${(q.score*100).toFixed(0)}/100</span><h4>${escapeHtml(q.question)}</h4><p>${escapeHtml(q.reason)}</p>`:`<div class="empty-check">✓</div><h4>Every current question is answered.</h4><p>Review the brief before confirming scope with the client.</p>`;
}
function renderCalibration(){
  const qs=state.project.state.questions; const cal=state.project.state.calibration;
  if(!qs.length){$('#calibration-comparison').innerHTML='<div class="comparison-box"><span>ADAPTIVE VS STATIC</span><strong>No open questions</strong><small>All current questions resolved</small></div>';return;}
  const adaptive=qs[0]; const staticFirst=[...qs].sort((a,b)=>a.static_rank-b.static_rank)[0];
  $('#calibration-comparison').innerHTML=`<div class="comparison-box"><span>ADAPTIVE FIRST</span><strong>${escapeHtml(adaptive.requirement_id)}</strong><small>Rank #1 · score ${(adaptive.score*100).toFixed(0)}</small></div><div class="comparison-box"><span>STATIC BASELINE FIRST</span><strong>${escapeHtml(staticFirst.requirement_id)}</strong><small>Rank #${staticFirst.static_rank} · source-order baseline</small></div>`;
}
function renderRequirements(){
  $('#original-request-text').textContent=state.project.request_text;
  const req=state.project.state.requirements.filter(r=>state.filter==='all'||r.status===state.filter);
  $('#requirement-list').innerHTML=req.map(r=>`<article class="requirement-card"><div class="requirement-head"><span class="req-id">${r.id}</span><strong>${escapeHtml(r.category.replaceAll('_',' ').toUpperCase())}</strong><span class="req-category">${escapeHtml(r.key.replaceAll('_',' '))}</span>${badge(r.status)}</div><div class="requirement-statement">${escapeHtml(r.statement)}</div>${r.evidence_quote?`<div class="evidence-box"><span>↳ ${r.evidence_source==='client_answer'?'CLIENT ANSWER EVIDENCE':'ORIGINAL REQUEST EVIDENCE'}</span>“${escapeHtml(r.evidence_quote)}”</div>`:`<div class="evidence-box missing-box"><span>＋ NOT STATED</span>No supporting phrase was found in the original request. This is an open decision, not an extracted fact.</div>`}${r.vague_terms?.length?`<div style="margin-top:8px">${r.vague_terms.map(t=>`<span class="vague-tag">Vague: ${escapeHtml(t)}</span>`).join('')}</div>`:''}<div class="review-note">${escapeHtml(r.review_note||'')}</div>${r.answer?`<form class="answer-form change-answer-form" data-answer-id="${r.id}" style="margin-top:10px"><input name="answer" required minlength="2" maxlength="3000" placeholder="Submit a revised answer to test conflict tracking…" aria-label="Revised client answer"><button type="submit">Update answer</button></form>`:''}<section class="acceptance-draft"><div class="acceptance-draft-head"><span class="acceptance-kicker">TEST NOTES · DRAFT</span><span class="pending-label">CLIENT CONFIRMATION REQUIRED</span></div><ul>${(r.acceptance_checks?.length?r.acceptance_checks:[r.acceptance_criteria]).map(check=>`<li>${escapeHtml(check)}</li>`).join('')}</ul></section></article>`).join('')||'<div class="empty-state"><h3>No requirements in this filter</h3><p>Choose another status to view the register.</p></div>';
}
function renderQuestions(){
  const qs=state.project.state.questions; $('#question-summary').textContent=`${qs.length} OPEN · ADAPTIVE PRIORITY`;
  $('#no-questions').classList.toggle('hidden',qs.length>0);
  $('#question-list').innerHTML=qs.map((q,i)=>{
    const r=state.project.state.requirements.find(x=>x.id===q.requirement_id); if(!r)return '';
    const conflict=r.conflict;
    return `<article class="question-card ${i===0?'top-question':''}"><div class="question-top"><span class="rank-num">${String(i+1).padStart(2,'0')}</span><strong>${escapeHtml(r.statement)}</strong><span class="score-chip">${Math.round(q.score*100)} / 100</span></div><h3>${escapeHtml(q.question)}</h3><p class="question-explain">${escapeHtml(q.reason)}</p><div class="question-factors"><span class="factor-chip">Impact <b>${q.factors.impact.toFixed(2)}</b></span><span class="factor-chip">Dependency <b>${q.factors.dependency.toFixed(2)}</b></span><span class="factor-chip">Uncertainty <b>${q.factors.uncertainty.toFixed(2)}</b></span><span class="factor-chip">Blockers <b>${q.factors.blocker_coverage.toFixed(2)}</b></span></div><div class="baseline-note">Adaptive rank #${q.adaptive_rank} · Static baseline #${q.static_rank} · ${q.rank_change>0?`moved up ${q.rank_change}`:q.rank_change<0?`moved down ${Math.abs(q.rank_change)}`:'same position'}</div>${conflict?`<div class="conflict-box"><strong>⚠ Conflicting answers need your decision</strong><p><b>Existing:</b> ${escapeHtml(conflict.existing)}<br><b>Latest:</b> ${escapeHtml(conflict.latest)}</p><div class="conflict-choices"><button data-resolve="existing" data-id="${r.id}">Keep existing</button><button data-resolve="latest" data-id="${r.id}">Accept latest</button></div></div>`:`<form class="answer-form" data-answer-id="${r.id}"><input name="answer" required minlength="2" maxlength="3000" placeholder="Type the client's answer…" aria-label="Client answer"><button type="submit">Save answer →</button></form>`}</article>`;
  }).join('');
}
function wrapGraphLabel(value, maxChars=31, maxLines=4) {
  const words=String(value||'').trim().split(/\s+/).filter(Boolean);
  const lines=[]; let line='';
  for(let word of words){
    if(word.length>maxChars){
      if(line){lines.push(line);line='';}
      while(word.length>maxChars){lines.push(word.slice(0,maxChars));word=word.slice(maxChars);}
      if(word)line=word;
      continue;
    }
    const candidate=line?`${line} ${word}`:word;
    if(candidate.length>maxChars && line){lines.push(line);line=word;}else{line=candidate;}
  }
  if(line)lines.push(line);
  if(lines.length>maxLines){
    lines.length=maxLines;
    const last=lines[maxLines-1];
    lines[maxLines-1]=last.length>=maxChars?`${last.slice(0,maxChars-1)}…`:`${last}…`;
  }else if(words.join(' ').length>lines.join(' ').length && lines.length===maxLines){
    lines[maxLines-1]=`${lines[maxLines-1].replace(/…$/,'')}…`;
  }
  return lines;
}
function calculateGraphLayers(nodes, edges){
  const ids=nodes.map(n=>n.id), valid=new Set(ids);
  const indegree=new Map(ids.map(id=>[id,0]));
  const outgoing=new Map(ids.map(id=>[id,[]]));
  edges.forEach(edge=>{
    if(!valid.has(edge.from)||!valid.has(edge.to)||edge.from===edge.to)return;
    outgoing.get(edge.from).push(edge.to);
    indegree.set(edge.to,(indegree.get(edge.to)||0)+1);
  });
  const queue=ids.filter(id=>indegree.get(id)===0).sort((a,b)=>Number(a.slice(1))-Number(b.slice(1)));
  const levels=new Map(ids.map(id=>[id,0])); let visited=0;
  while(queue.length){
    const current=queue.shift(); visited++;
    for(const next of outgoing.get(current)){
      levels.set(next,Math.max(levels.get(next)||0,(levels.get(current)||0)+1));
      indegree.set(next,indegree.get(next)-1);
      if(indegree.get(next)===0)queue.push(next);
    }
  }
  // Defensive fallback: keep any malformed cyclic nodes visible in a final layer.
  if(visited<ids.length){
    const maxLevel=Math.max(0,...levels.values())+1;
    ids.filter(id=>!queue.includes(id)&&indegree.get(id)>0).forEach(id=>levels.set(id,maxLevel));
  }
  const maxLevel=Math.max(0,...levels.values());
  const layers=Array.from({length:maxLevel+1},()=>[]);
  nodes.forEach(node=>layers[levels.get(node.id)||0].push(node));
  layers.forEach(layer=>layer.sort((a,b)=>Number(a.id.slice(1))-Number(b.id.slice(1))));
  return layers;
}
function renderGraph(){
  const graph=state.project.state.graph||{nodes:[],edges:[]};
  const reqs=state.project.state.requirements||[];
  const nodes=graph.nodes||[], edges=graph.edges||[];
  if(!nodes.length){$('#graph-canvas').innerHTML='<p class="muted-small">No requirements are available to map yet.</p>';$('#dependency-list').innerHTML='';return;}
  const layers=calculateGraphLayers(nodes,edges);
  const nodeW=268,nodeH=116,marginX=54,marginY=38,gapX=104,gapY=34;
  const maxRows=Math.max(1,...layers.map(layer=>layer.length));
  const width=Math.max(760,marginX*2+layers.length*nodeW+Math.max(0,layers.length-1)*gapX);
  const height=marginY*2+maxRows*nodeH+Math.max(0,maxRows-1)*gapY;
  const positions={};
  layers.forEach((layer,col)=>{
    const offset=(maxRows-layer.length)*(nodeH+gapY)/2;
    layer.forEach((node,row)=>{
      positions[node.id]={x:marginX+nodeW/2+col*(nodeW+gapX),y:marginY+offset+row*(nodeH+gapY)};
    });
  });
  const statusColor={confirmed:'#87ad86',unclear:'#d39a58',missing:'#a493d1'};
  let svg=`<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="Requirement dependency map. Columns show prerequisite-to-dependent layers.">`;
  svg+=`<defs><marker id="clarifypath-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="#879783"/></marker></defs>`;
  edges.forEach((edge,index)=>{
    const source=positions[edge.from],target=positions[edge.to];if(!source||!target)return;
    const sx=source.x+nodeW/2-2,sy=source.y+nodeH/2;
    const ex=target.x-nodeW/2+2,ey=target.y+nodeH/2;
    const mid=sx+(ex-sx)*0.52;
    const d=`M ${sx} ${sy} C ${mid} ${sy}, ${mid} ${ey}, ${ex} ${ey}`;
    const isVerification=edge.kind==='verification'||edge.label==='must be verified by';
    const stroke=isVerification?'#b5ae9c':'#789681';
    const strokeWidth=isVerification?'1.15':'1.9';
    const dash=isVerification?'2 7':'5 5';
    const opacity=isVerification?'.38':'.88';
    svg+=`<path class="graph-edge ${isVerification?'verification-edge':'workflow-edge'}" data-edge-index="${index}" d="${d}" fill="none" stroke="${stroke}" stroke-width="${strokeWidth}" stroke-dasharray="${dash}" opacity="${opacity}" marker-end="url(#clarifypath-arrow)"><title>${escapeHtml(edge.label||'informs')} · ${isVerification?'verification traceability':'workflow dependency'}</title></path>`;
  });
  nodes.forEach(node=>{
    const point=positions[node.id];
    const req=reqs.find(item=>item.id===node.id);
    const full=String(req?.statement||node.statement||node.label||node.id);
    const color=statusColor[node.status]||'#9aa998';
    const lines=wrapGraphLabel(full);
    const tspans=lines.map((line,i)=>`<tspan x="${point.x}" y="${point.y+27+i*17}">${escapeHtml(line)}</tspan>`).join('');
    const label=`${node.id}, ${fmtStatus(node.status)}: ${full}`;
    svg+=`<g class="graph-node" tabindex="0" role="group" aria-label="${escapeHtml(label)}"><title>${escapeHtml(full)}&#10;${escapeHtml(fmtStatus(node.status))} · ${escapeHtml(node.id)}</title><rect x="${point.x-nodeW/2}" y="${point.y}" width="${nodeW}" height="${nodeH}" rx="10" fill="#30463a" stroke="${color}" stroke-width="2.2"/><text class="node-label" text-anchor="middle">${tspans}</text><text class="node-sub" x="${point.x}" y="${point.y+101}" text-anchor="middle">${escapeHtml(node.id)} · ${escapeHtml(node.status)}</text></g>`;
  });
  svg+='</svg>';
  $('#graph-canvas').innerHTML=svg;
  const reqById=new Map(reqs.map(item=>[item.id,item]));
  $('#dependency-list').innerHTML=edges.map(edge=>{
    const from=reqById.get(edge.from),to=reqById.get(edge.to);
    return `<div class="dependency-item"><div><b>${escapeHtml(edge.from)} · ${escapeHtml(from?.statement||edge.from)}</b></div><span class="dependency-arrow">${escapeHtml(edge.label||'informs')} →</span><div><b>${escapeHtml(edge.to)} · ${escapeHtml(to?.statement||edge.to)}</b></div></div>`;
  }).join('')||'<div class="dependency-item">No meaningful dependency links were identified in this request. This is preferable to inventing relationships.</div>';
}
async function fetchBrief(){const brief=await api(`/projects/${state.project.id}/brief`);state.brief=brief.markdown;return brief;}
async function renderBrief(){
  const brief=await fetchBrief(); const editor=$('#brief-editor'); if(document.activeElement!==editor || !editor.dataset.edited){editor.value=state.brief;editor.dataset.edited='';}
  $('#brief-counts').textContent=`${brief.confirmed_count} confirmed · ${brief.unresolved_count} open`;
  const req=state.project.state.requirements;
  $('#acceptance-list').innerHTML=req.slice(0,8).map(r=>`<div class="acceptance-item"><strong>${escapeHtml(r.id)} · ${escapeHtml(r.statement.slice(0,48))}${r.statement.length>48?'…':''}</strong><small class="acceptance-side-status">${r.status==='confirmed'?'● Source/answer confirmed':'○ Requirement still open'} · DRAFT CHECKS</small><p>${escapeHtml((r.acceptance_checks?.[0]||r.acceptance_criteria||'Client review required.'))}</p></div>`).join('');
}
async function renderHistory(){
  const p=state.project,changes=p.state.scope_changes||[];$('#history-revision-count').textContent=`REVISION ${String(p.state.revision_count||1).padStart(2,'0')}`;
  $('#scope-change-list').innerHTML=changes.length?changes.slice().reverse().map(c=>`<div class="scope-change"><strong>${escapeHtml(c.key.replaceAll('_',' '))}<span class="change-type">${escapeHtml(c.type)}</span></strong><p><b>Before:</b> ${escapeHtml(c.before)}<br><b>After:</b> ${escapeHtml(c.after)}<br><b>Affected dependencies:</b> ${c.affected_dependencies?.length?escapeHtml(c.affected_dependencies.join(', ')):'None identified'}</p></div>`).join(''):'<p class="muted-small" style="padding-top:15px">No request revisions detected yet. Use the comparison field above to track a change.</p>';
  try{const data=await api(`/projects/${p.id}/events`);state.events=data.events;$('#activity-list').innerHTML=data.events.map(e=>`<div class="activity-item"><span class="activity-line"></span><div><strong>${escapeHtml(e.event_type.replaceAll('_',' '))}</strong><small>${escapeHtml(e.note||e.new_value||'Project event')} · ${new Date(e.created_at).toLocaleString()}</small></div></div>`).join('')||'<p class="muted-small">No activity yet.</p>';}catch{$('#activity-list').innerHTML='<p class="muted-small">Activity log unavailable.</p>';}
}
function switchTab(tab){
  state.tab=tab; $$('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.tab===tab)); $$('.tab-button').forEach(x=>x.classList.toggle('active',x.dataset.tab===tab)); $$('.tab-panel').forEach(x=>x.classList.toggle('active',x.id===`panel-${tab}`)); $('#breadcrumb-current').textContent=tab==='dependencies'?'Dependency map':tab==='brief'?'Project brief':tab.charAt(0).toUpperCase()+tab.slice(1);
  if(tab==='brief')renderBrief();if(tab==='history')renderHistory();window.scrollTo({top:0,behavior:'smooth'});
}
async function analyze(){
  const text=$('#request-text').value.trim(); if(text.length<20){$('#form-error').textContent='Please enter at least 20 characters so ClarifyPath can inspect the request.';$('#form-error').classList.remove('hidden');return;}
  $('#form-error').classList.add('hidden');loading(true,'Reading your project request…','Finding source evidence, vague wording and missing decisions');$('#analyze-button').disabled=true;
  try{const p=await api('/projects',{method:'POST',body:JSON.stringify({request_text:text,project_type:$('#project-type').value,title:$('#project-title').value.trim()||null})});state.tab='overview';showDashboard(p);toast('Request mapped. Review the source and draft test notes before sign-off.');}
  catch(e){$('#form-error').textContent=e.message;$('#form-error').classList.remove('hidden');}
  finally{loading(false);$('#analyze-button').disabled=false;}
}
async function saveAnswer(form){const id=form.dataset.answerId;const input=$('input[name="answer"]',form);const answer=input.value.trim();if(answer.length<2){toast('Enter an answer with at least 2 non-space characters.');input.focus();return;}const button=$('button',form);button.disabled=true;button.textContent='Saving…';try{const p=await api(`/projects/${state.project.id}/answer`,{method:'POST',body:JSON.stringify({requirement_id:id,answer})});showDashboard(p);switchTab('questions');toast('Answer saved and requirement state updated.');}catch(e){toast(e.message);}finally{button.disabled=false;button.textContent='Save answer →';}}
async function resolveConflict(button){button.disabled=true;try{const p=await api(`/projects/${state.project.id}/resolve`,{method:'POST',body:JSON.stringify({requirement_id:button.dataset.id,choice:button.dataset.resolve})});showDashboard(p);switchTab('questions');toast('Conflict resolved. Both versions remain in history.');}catch(e){toast(e.message);}finally{button.disabled=false;}}
async function revise(){const text=$('#revise-text').value.trim();if(text.length<20){toast('Enter a revised request with at least 20 characters.');return;}const btn=$('#revise-button');btn.disabled=true;btn.textContent='Comparing…';loading(true,'Comparing scope revisions…','Looking for added, changed and removed statements');try{const p=await api(`/projects/${state.project.id}/revise`,{method:'POST',body:JSON.stringify({updated_request:text})});showDashboard(p);switchTab('history');toast(`${p.state.scope_changes.length} scope change(s) detected in this revision.`);}catch(e){toast(e.message);}finally{btn.disabled=false;btn.textContent='Compare revision →';loading(false);}}
async function runCalibration(){
  const btn=$('#run-calibration');const results=$('#calibration-lab-results');btn.disabled=true;btn.textContent='Running scenarios…';
  try{const data=await api('/calibration');results.innerHTML=data.results.map(s=>`<div class="calibration-scenario"><div class="scenario-heading"><strong>${escapeHtml(s.name)}</strong><span>${s.open_question_count} open questions · ${s.questions_reordered} reordered</span></div><div class="scenario-compare"><div><small>ADAPTIVE FIRST</small><b>${s.adaptive_first?escapeHtml(s.adaptive_first.question):'No open questions'}</b><em>${s.adaptive_first?`Score ${(s.adaptive_first.score*100).toFixed(0)}/100`:''}</em></div><div><small>STATIC FIRST</small><b>${s.static_first?escapeHtml(s.static_first.question):'No open questions'}</b><em>${s.static_first?'Source-order baseline':''}</em></div></div></div>`).join('')+`<p class="muted-small">${escapeHtml(data.disclaimer)}</p>`;toast('Three calibration scenarios completed.');}
  catch(e){results.textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='Run 3-scenario comparison →';}
}
async function copyQuestions(){const qs=state.project?.state.questions||[];if(!qs.length){toast('There are no open questions to copy.');return;}const text=qs.map((q,i)=>`${i+1}. ${q.question}`).join('\n');try{await navigator.clipboard.writeText(text);toast('Prioritized questions copied.');}catch{toast('Clipboard access was blocked. Copy the questions from the list.');}}
function downloadBrief(){const text=$('#brief-editor').value;const blob=new Blob([text],{type:'text/markdown;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=`${state.project.title.toLowerCase().replace(/[^a-z0-9]+/g,'-')}-brief.md`;document.body.appendChild(a);a.click();a.remove();window.setTimeout(()=>URL.revokeObjectURL(url),1500);toast('Editable Markdown brief downloaded.');}
async function copyBrief(){try{await navigator.clipboard.writeText($('#brief-editor').value);toast('Project brief copied to clipboard.');}catch{toast('Clipboard access was blocked. Select and copy the brief manually.');}}
function newProject(){state.project=null;state.tab='overview';state.filter='all';$$('.filter-chip').forEach(x=>x.classList.toggle('active',x.dataset.filter==='all'));storageRemove('clarifypath-project-id');$('#project-switcher').value='';$('#dashboard-page').classList.add('hidden');$('#intro-page').classList.remove('hidden');$('#request-text').value='';$('#project-title').value='';$('#char-count').textContent='0 / 12,000';$('#form-error').classList.add('hidden');}

$('#request-text').addEventListener('input',e=>$('#char-count').textContent=`${e.target.value.length.toLocaleString()} / 12,000`);
$('#load-demo').addEventListener('click',()=>{const isMobile=$('#project-type').value==='mobile_app';const text=isMobile?mobileDemoText:demoText;$('#request-text').value=text;$('#project-title').value=isMobile?'Field Inspection Mobile App':'Clothing Store E-commerce Website';$('#char-count').textContent=`${text.length} / 12,000`;$('#request-text').focus();});
$('#analyze-button').addEventListener('click',analyze);$('#new-project').addEventListener('click',newProject);$('#project-switcher').addEventListener('change',e=>openRecentProject(e.target.value));$('#edit-request').addEventListener('click',()=>{switchTab('history');$('#revise-text').focus();});
$$('[data-tab]').forEach(el=>el.addEventListener('click',()=>{if(state.project)switchTab(el.dataset.tab);}));
$$('[data-open-tab]').forEach(el=>el.addEventListener('click',()=>switchTab(el.dataset.openTab)));
$$('.filter-chip').forEach(el=>el.addEventListener('click',()=>{state.filter=el.dataset.filter;$$('.filter-chip').forEach(x=>x.classList.toggle('active',x===el));renderRequirements();}));
$('#dashboard-page').addEventListener('submit',e=>{if(e.target.matches('.answer-form')){e.preventDefault();saveAnswer(e.target);}});
$('#question-list').addEventListener('click',e=>{const b=e.target.closest('[data-resolve]');if(b)resolveConflict(b);});
$('#revise-button').addEventListener('click',revise);$('#run-calibration').addEventListener('click',runCalibration);$('#copy-questions').addEventListener('click',copyQuestions);$('#copy-brief').addEventListener('click',copyBrief);$('#download-brief').addEventListener('click',downloadBrief);
$('#brief-editor').addEventListener('input',()=>{$('#brief-save-indicator').textContent='EDITED';$('#brief-save-indicator').style.color='#f0c27a';$('#brief-editor').dataset.edited='1';});

(async()=>{const saved=storageGet('clarifypath-project-id');if(saved){try{const p=await api(`/projects/${encodeURIComponent(saved)}`);showDashboard(p);}catch{storageRemove('clarifypath-project-id');await refreshProjectSwitcher('');}}else{await refreshProjectSwitcher('');}})();
