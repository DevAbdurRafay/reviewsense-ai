/* ============================================================
   ReviewSense AI — script.js
   Burnt Orange #FC6C26 | Glassmorphism Dark
   ============================================================ */
'use strict';

/* ══ CONSTANTS ══════════════════════════════════════════════ */
const EMOJI_MAP = {
  happy:'1f604', sad:'1f622', angry:'1f621', fear:'1f631',
  surprise:'1f632', neutral:'1f610',
};
const EMOJI_LABEL = {
  happy:'happy face', sad:'sad face', angry:'angry face',
  fear:'fearful face', surprise:'surprised face', neutral:'neutral face',
};

/* Brand colours */
const AC   = '#FC6C26';
const AC22 = 'rgba(252,108,38,.22)';
const TX_M = 'rgba(255,244,214,.62)';
const BD   = 'rgba(252,108,38,.14)';

/* Preview card cycling data */
const PREVIEW_DATA = [
  { text:'"Finally found a burger spot in town that doesn\'t skimp on the cheese…"', s:'Positive', e:'Happy',    emoji:'😊', sc:94, ec:97, pos:['found','best','cheese'], neg:['skimp'] },
  { text:'"Arrived completely shattered. Customer support just sent an automated reply."', s:'Negative', e:'Angry',    emoji:'😡', sc:89, ec:85, pos:[], neg:['shattered','automated'] },
  { text:'"It really hurts to see my favourite restaurant close after thirty years."', s:'Negative', e:'Sad',     emoji:'😢', sc:76, ec:91, pos:['favourite'], neg:['hurts','close'] },
  { text:'"I was absolutely shocked. Nobody told me the store had moved."', s:'Negative', e:'Surprise', emoji:'😲', sc:82, ec:88, pos:[], neg:['shocked','nothing'] },
  { text:'"The flavours were incredible, best meal I\'ve had in years. Truly outstanding."', s:'Positive', e:'Happy',    emoji:'😊', sc:97, ec:93, pos:['incredible','best','outstanding'], neg:[] },
];

/* ══ HELPERS ════════════════════════════════════════════════ */
const $   = id => document.getElementById(id);
const esc = s  => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
function getVar(n){ return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }

function showToast(msg){
  const el = $('app-toast'); const msgEl = $('toast-msg');
  if(!el||!msgEl) return;
  msgEl.textContent = msg;
  if(window.bootstrap){ new bootstrap.Toast(el,{delay:3200}).show(); }
}

function stagger(blocks){
  blocks.forEach((el,i)=>{ if(!el) return; setTimeout(()=>el.classList.add('in'), i*75); });
}

/* ══ SCROLL REVEAL ══════════════════════════════════════════ */
function initScrollReveal(){
  const io = new IntersectionObserver(entries=>{
    entries.forEach(e=>{
      if(e.isIntersecting){ e.target.classList.add('visible'); io.unobserve(e.target); }
    });
  },{threshold:0.12,rootMargin:'0px 0px -40px 0px'});

  document.querySelectorAll('.reveal').forEach(el=>{
    /* Stagger siblings by their index */
    const delay = el.style.transitionDelay || '0s';
    el.style.transitionDelay = delay;
    io.observe(el);
  });
}

/* ══ PREVIEW CARD CYCLING ═══════════════════════════════════ */
let _prevIdx = 0;

function updatePreview(idx){
  const d = PREVIEW_DATA[idx];

  /* Fade out */
  const reviewEl = $('prev-review-text');
  const emojiEl  = $('prev-emoji');
  if(reviewEl) reviewEl.style.opacity='0';
  if(emojiEl)  emojiEl.style.opacity ='0';

  setTimeout(()=>{
    if(reviewEl) reviewEl.textContent = d.text;

    const sL  = $('prev-s-label');
    const eL  = $('prev-e-label');
    const sB  = $('prev-s-bar');
    const eB  = $('prev-e-bar');
    const sC  = $('prev-s-conf');
    const eC  = $('prev-e-conf');

    if(sL)  sL.textContent = d.s;
    if(eL)  eL.textContent = d.e;
    if(sB)  sB.style.width = d.sc+'%';
    if(eB)  eB.style.width = d.ec+'%';
    if(sC)  sC.textContent = d.sc+'% confidence';
    if(eC)  eC.textContent = d.ec+'% confidence';

    /* Update emoji */
    if(emojiEl){
      emojiEl.textContent = d.emoji;
      emojiEl.style.opacity='1';
      emojiEl.style.transform='scale(0.5)';
      requestAnimationFrame(()=>{
        emojiEl.style.transition='opacity .3s ease,transform .4s cubic-bezier(.34,1.56,.64,1)';
        emojiEl.style.transform='scale(1)';
      });
    }

    /* Update words */
    const wordsEl = document.querySelector('.preview-words');
    if(wordsEl){
      const all = [...d.pos.map(w=>`<span class="pw-pos">${w}</span>`),
                   ...d.neg.map(w=>`<span class="pw-neg">${w}</span>`),
                   '<span>and</span>','<span>the</span>','<span>it</span>'];
      wordsEl.innerHTML = all.slice(0,8).join('');
    }

    /* Fade back in */
    if(reviewEl){ reviewEl.style.opacity='1'; }
  }, 320);
}

function initPreviewCycle(){
  /* Show initial data instantly */
  updatePreview(0);

  /* Cycle every 3.5 s */
  setInterval(()=>{
    _prevIdx = (_prevIdx+1) % PREVIEW_DATA.length;
    updatePreview(_prevIdx);
  }, 3500);
}

/* ══ EMOJI LOADER ═══════════════════════════════════════════ */
const _lottieInstances = new Map();
const _lottieOK  = new Set();
const _lottieBAD = new Set();

const _ioEmoji = new IntersectionObserver(entries=>{
  entries.forEach(e=>{
    const a = _lottieInstances.get(e.target.id);
    if(a){ e.isIntersecting ? a.play() : a.pause(); }
  });
},{threshold:0.1});

function _popIn(el){
  el.classList.remove('emoji-ready','emoji-pop');
  void el.offsetWidth;
  el.classList.add('emoji-ready','emoji-pop');
}

function loadEmoji(el, key){
  if(!el||!key) return;
  const code = EMOJI_MAP[key]; if(!code) return;
  if(!el.id) el.id='emoji-'+Math.random().toString(36).slice(2);
  const id = el.id;
  const old = _lottieInstances.get(id);
  if(old){ try{old.destroy();}catch(_){} _lottieInstances.delete(id); _ioEmoji.unobserve(el); }
  el.innerHTML=''; el.classList.remove('emoji-ready','emoji-pop');
  el.setAttribute('aria-label',EMOJI_LABEL[key]||key);
  const jsonPath=`/emoji/${code}.json`;

  function mountLottie(){
    if(typeof lottie==='undefined'){ mountNative(); return; }
    const anim=lottie.loadAnimation({container:el,renderer:'svg',loop:true,autoplay:false,path:jsonPath});
    anim.addEventListener('DOMLoaded',()=>{ _lottieOK.add(code); anim.play(); _popIn(el); });
    anim.addEventListener('error',()=>{ _lottieBAD.add(code); anim.destroy(); _lottieInstances.delete(id); mountNative(); });
    setTimeout(()=>{
      if(!_lottieOK.has(code)&&!_lottieBAD.has(code)){
        _lottieBAD.add(code); try{anim.destroy();}catch(_){} _lottieInstances.delete(id); mountNative();
      }
    },4000);
    _lottieInstances.set(id,anim); el.dataset.emojiId=id; _ioEmoji.observe(el);
  }

  function mountNative(){
    el.innerHTML='';
    const pts=code.split('-').map(c=>parseInt(c,16));
    el.innerHTML=`<span class="emoji-fallback" role="img" aria-label="${EMOJI_LABEL[key]||key}">${String.fromCodePoint(...pts)}</span>`;
    _popIn(el);
  }

  if(_lottieBAD.has(code)){ mountNative(); return; }
  if(_lottieOK.has(code)){ mountLottie(); return; }
  fetch(jsonPath,{method:'HEAD'})
    .then(r=>{ if(r.ok){_lottieOK.add(code);mountLottie();}else{_lottieBAD.add(code);mountNative();} })
    .catch(()=>{ _lottieBAD.add(code); mountNative(); });
}

/* ══ API ════════════════════════════════════════════════════ */
let _ctrl=null;
let _activeRequestId='',_activeRequestKind='';
const _userStoppedRequestIds=new Set();
function abortPrev(){
  if(_ctrl){
    if(_activeRequestId)fetch(`/api/cancel/${encodeURIComponent(_activeRequestId)}`,{method:'POST',keepalive:true}).catch(()=>{});
    _ctrl.abort();
  }
  _ctrl=new AbortController();_activeRequestId='';_activeRequestKind='';return _ctrl.signal;
}
function stopActiveRequest(kind){
  const id=_activeRequestId;
  if(!id||_activeRequestKind!==kind)return;
  _userStoppedRequestIds.add(id);
  const button=$(kind==='analysis'?'analyze-stop':'batch-stop');
  if(button){button.disabled=true;button.textContent='Stopping…';}
  paintProgress(kind==='analysis'?'analysis':'batch',undefined,'Stopping after the current model step…');
  fetch(`/api/cancel/${encodeURIComponent(id)}`,{method:'POST'}).catch(()=>{}).finally(()=>{
    if(_activeRequestId===id&&_ctrl)_ctrl.abort();
  });
}

async function apiFetch(path,body,signal){
  const r=await fetch(path,{method:'POST',signal,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await r.json().catch(()=>({}));
  if(!r.ok){ const e=new Error(data?.detail?.message||data?.message||data?.detail||'Request failed'); e.data=data?.detail||data; e.status=r.status; throw e; }
  return data;
}

function makeRequestId(){
  return globalThis.crypto?.randomUUID?.()||`rs-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}
function paintProgress(prefix,percent,message){
  const value=percent===undefined||percent===null?null:Math.max(0,Math.min(100,Number(percent)||0));
  const fill=$(`${prefix}-progress-fill`),label=$(`${prefix}-progress-value`),note=$(`${prefix}-progress-message`);
  if(value!==null&&fill)fill.style.width=`${value}%`;
  if(value!==null&&label)label.textContent=`${Math.round(value)}%`;
  if(note&&message)note.textContent=message;
}
function watchRequestProgress(prefix,requestId,signal){
  let watching=true;
  const poll=async()=>{
    while(watching&&!signal?.aborted){
      try{
        const response=await fetch(`/api/progress/${encodeURIComponent(requestId)}`,{signal,cache:'no-store'});
        if(response.ok){
          const progress=await response.json();
          paintProgress(prefix,progress.percent,progress.message);
          if(Number(progress.percent)>=100)return;
        }
      }catch(err){if(signal?.aborted)return;}
      await new Promise(resolve=>setTimeout(resolve,300));
    }
  };
  poll();
  return ()=>{watching=false;};
}
const progressBeat=()=>new Promise(resolve=>setTimeout(resolve,380));

/* ══ HISTORY ════════════════════════════════════════════════ */
const HIST_KEY='rs-history';
function histLoad(){ try{return JSON.parse(localStorage.getItem(HIST_KEY)||'[]');}catch(_){return[];} }
function histSave(a){ try{localStorage.setItem(HIST_KEY,JSON.stringify(a));}catch(_){} }
function histAdd(entry){ const a=histLoad(); a.unshift(entry); if(a.length>20)a.length=20; histSave(a); }

function renderHistory(onSelect){
  const list=$('history-list'), wrap=$('history-wrap'), empty=$('history-empty');
  if(!list) return;
  const items=histLoad();
  Array.from(list.children).forEach(c=>{ if(c!==empty)c.remove(); });
  if(!items.length){ if(empty)empty.style.display=''; if(wrap)wrap.style.display='none'; return; }
  if(empty)empty.style.display='none';
  if(wrap)wrap.style.display='';
  items.forEach(item=>{
    const btn=document.createElement('button');
    btn.className='hist-item';
    btn.setAttribute('aria-label','Reopen: '+item.text.slice(0,60));
    btn.innerHTML=`<span class="hist-dot ${item.sentiment}" aria-hidden="true"></span><span class="hist-txt">${esc(item.text.slice(0,90))}</span><span class="hint-text" style="flex-shrink:0;text-transform:capitalize">${item.sentiment} · ${item.emotion}</span>`;
    btn.addEventListener('click',()=>onSelect(item));
    list.appendChild(btn);
  });
}

/* ══ CHARTS ════════════════════════════════════════════════ */
let _sChart=null, _eRadar=null;

const TOOLTIP_DEFAULTS = {
  backgroundColor:'rgba(12,7,4,.92)',borderColor:BD,borderWidth:1,
  titleColor:AC,bodyColor:TX_M,padding:10,cornerRadius:8,
};

function buildSentimentDoughnut(probs){
  const canvas=$('s-chart'); if(!canvas||typeof Chart==='undefined') return;
  if(_sChart){_sChart.destroy();_sChart=null;}
  const labels=Object.keys(probs), vals=Object.values(probs);
  const chosen=labels[vals.indexOf(Math.max(...vals))];
  const colors=labels.map(l=>l===chosen?AC:AC22);
  _sChart=new Chart(canvas,{
    type:'doughnut',
    data:{labels,datasets:[{data:vals,backgroundColor:colors,borderWidth:0,hoverOffset:7}]},
    options:{
      cutout:'68%',responsive:true,
      plugins:{
        legend:{position:'bottom',labels:{color:TX_M,font:{family:'Montserrat',size:11},padding:12,boxWidth:10}},
        tooltip:{...TOOLTIP_DEFAULTS,callbacks:{label:ctx=>`${ctx.label}: ${(ctx.parsed*100).toFixed(1)}%`}},
      },
    },
  });
}

function buildEmotionBars(probs){
  const wrap=$('e-hbars'); if(!wrap) return;
  wrap.innerHTML='';
  const vals=Object.values(probs), max=Math.max(...vals);
  Object.entries(probs).forEach(([lbl,v])=>{
    const chosen=v===max;
    wrap.insertAdjacentHTML('beforeend',`
      <div class="hbar-item">
        <span class="hbar-lbl">${esc(lbl)}</span>
        <div class="hbar-track"><div class="hbar-fill${chosen?' chosen':''}" style="width:${(v*100).toFixed(1)}%"></div></div>
        <span class="hbar-val">${(v*100).toFixed(0)}%</span>
      </div>`);
  });
}

function buildEmotionRadar(probs){
  const canvas=$('e-radar'); if(!canvas||typeof Chart==='undefined') return;
  if(_eRadar){_eRadar.destroy();_eRadar=null;}
  _eRadar=new Chart(canvas,{
    type:'radar',
    data:{
      labels:Object.keys(probs),
      datasets:[{data:Object.values(probs),borderColor:AC,backgroundColor:'rgba(252,108,38,.12)',borderWidth:2,pointBackgroundColor:AC,pointRadius:3}],
    },
    options:{
      responsive:true,
      scales:{r:{suggestedMin:0,suggestedMax:1,ticks:{color:TX_M,font:{size:9},stepSize:.25,backdropColor:'transparent'},grid:{color:BD},pointLabels:{color:TX_M,font:{family:'Montserrat',size:10}}}},
      plugins:{legend:{display:false},tooltip:{...TOOLTIP_DEFAULTS}},
    },
  });
}

function buildWordImportance(wiData,mode){
  const wrap=$('wi-text'); if(!wrap||!wiData) return;
  wrap.dataset.mode=mode;
  const scores=wiData[mode]||[], scoreMap={};
  scores.forEach(({word,score})=>{ scoreMap[word]=score; });
  const raw=$('review-input').value;
  if(!raw){ wrap.innerHTML='<span class="hint-text">No data.</span>'; return; }
  wrap.innerHTML=raw.split(/\b/).map(tok=>{
    const key=tok.toLowerCase().replace(/[^a-z0-9]/g,'');
    if(scoreMap[key]!==undefined){
      const s=scoreMap[key], cls=s>0?'wi-pos':'wi-neg', marker=s>0?'+':'−';
      const kind=mode==='emotion'?'Emotion cue':'Sentiment cue';
      return `<span class="wi-word ${cls}" title="${kind}: ${marker}${Math.abs(s).toFixed(3)} importance" role="mark">${esc(tok)}</span>`;
    }
    return esc(tok);
  }).join('');
}

/* ══ ANALYZER ═══════════════════════════════════════════════ */
let _currentResult=null;

function initAnalyzer(){
  const textarea=$('review-input');
  const counter=$('char-counter');
  const analyzeBtn=$('analyze-btn');
  const clearBtn=$('clear-btn');
  const stopBtn=$('analyze-stop');
  const hint=$('non-latin-hint');
  if(!textarea) return;

  textarea.addEventListener('input',()=>{
    const len=textarea.value.length;
    if(counter){counter.textContent=`${len} / 5000`;counter.classList.toggle('warn',len>4800);}
    if(hint){hint.style.display=/[^\u0000-\u024F\s]/.test(textarea.value)?'':'none';}
    textarea.style.height='auto';
    textarea.style.height=Math.min(textarea.scrollHeight,340)+'px';
  });

  textarea.addEventListener('keydown',e=>{
    if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();doAnalyze();}
  });

  $('e-bars-btn')&&$('e-bars-btn').addEventListener('click',()=>setEmoChartMode('bars'));
  $('e-radar-btn')&&$('e-radar-btn').addEventListener('click',()=>setEmoChartMode('radar'));
  $('wi-s-btn')&&$('wi-s-btn').addEventListener('click',()=>setWiMode('sentiment'));
  $('wi-e-btn')&&$('wi-e-btn').addEventListener('click',()=>setWiMode('emotion'));

  analyzeBtn&&analyzeBtn.addEventListener('click',doAnalyze);
  stopBtn&&stopBtn.addEventListener('click',()=>stopActiveRequest('analysis'));

  clearBtn&&clearBtn.addEventListener('click',()=>{
    textarea.value=''; textarea.dispatchEvent(new Event('input'));
    hideValMsg(); hideResults();
  });

  $('clear-history')&&$('clear-history').addEventListener('click',()=>{
    try{localStorage.removeItem(HIST_KEY);}catch(_){}
    renderHistory(reopenFromHistory);
  });

  $('fb-correct')&&$('fb-correct').addEventListener('click',()=>{
    sendFeedback(null,null); showToast('Thanks! Marked as correct.');
  });

  /* ── New card-picker feedback selection tracking ── */
  let _fbSentiment='', _fbEmotion='';

  document.querySelectorAll('.fb-card').forEach(btn=>{
    btn.addEventListener('click',()=>{
      document.querySelectorAll('.fb-card').forEach(b=>b.classList.remove('selected'));
      btn.classList.add('selected');
      _fbSentiment=btn.dataset.val;
    });
  });
  document.querySelectorAll('.fb-emo-card').forEach(btn=>{
    btn.addEventListener('click',()=>{
      document.querySelectorAll('.fb-emo-card').forEach(b=>b.classList.remove('selected'));
      btn.classList.add('selected');
      _fbEmotion=btn.dataset.val;
    });
  });
  /* Reset selections every time modal opens */
  $('fb-modal')?.addEventListener('show.bs.modal',()=>{
    _fbSentiment=''; _fbEmotion='';
    document.querySelectorAll('.fb-card,.fb-emo-card').forEach(b=>b.classList.remove('selected'));
  });

  $('fb-submit')&&$('fb-submit').addEventListener('click',()=>{
    if(!_fbSentiment && !_fbEmotion){ showToast('Please select at least one correction.'); return; }
    sendFeedback(_fbSentiment||null, _fbEmotion||null);
    bootstrap.Modal.getInstance($('fb-modal'))?.hide();
    showToast('Correction saved. Thank you!');
  });

  renderHistory(reopenFromHistory);
}

function setWiMode(mode){
  const selected=mode==='emotion'?'emotion':'sentiment';
  const sentimentButton=$('wi-s-btn'), emotionButton=$('wi-e-btn');
  sentimentButton&&sentimentButton.classList.toggle('active',selected==='sentiment');
  emotionButton&&emotionButton.classList.toggle('active',selected==='emotion');
  sentimentButton&&sentimentButton.setAttribute('aria-pressed',String(selected==='sentiment'));
  emotionButton&&emotionButton.setAttribute('aria-pressed',String(selected==='emotion'));
  const hint=$('wi-hint');
  if(hint)hint.textContent=selected==='emotion'?'Emotion cues are highlighted. Hover a word for its importance score.':'Sentiment cues are highlighted. Hover a word for its importance score.';
  if(_currentResult)buildWordImportance(_currentResult.word_importance,selected);
}
function setEmoChartMode(mode){
  $('e-bars-btn')&&$('e-bars-btn').classList.toggle('active',mode==='bars');
  $('e-radar-btn')&&$('e-radar-btn').classList.toggle('active',mode==='radar');
  $('e-bars-view').style.display=mode==='bars'?'':'none';
  $('e-radar-view').style.display=mode==='radar'?'':'none';
  if(mode==='radar'&&_currentResult)buildEmotionRadar(_currentResult.emotion.probabilities);
}

function hideValMsg(){ const m=$('val-msg'); if(m)m.style.display='none'; }
function showValMsg(title,tip){
  const m=$('val-msg'); if(!m) return;
  $('val-title').textContent=title; $('val-tip').textContent=tip||''; m.style.display='flex';
}
function hideResults(){ const w=$('results-wrap'); if(w)w.style.display='none'; }

async function doAnalyze(){
  const textarea=$('review-input');
  const btn=$('analyze-btn');
  const text=(textarea?.value||'').trim();
  if(!text) return;

  hideValMsg();
  if(btn){btn.classList.add('loading');btn.disabled=true;}

  const signal=abortPrev();
  const requestId=makeRequestId();
  _activeRequestId=requestId;_activeRequestKind='analysis';
  const stopBtn=$('analyze-stop');
  if(stopBtn){stopBtn.style.display='';stopBtn.disabled=false;stopBtn.textContent='Stop';}
  paintProgress('analysis',0,'Starting analysis…');
  const stopProgress=watchRequestProgress('analysis',requestId,signal);
  const wrap=$('results-wrap'), skel=$('skeleton'), content=$('result-content');
  if(wrap)wrap.style.display='';
  if(skel)skel.style.display='';
  if(content)content.style.display='none';
  document.querySelectorAll('.rblock').forEach(b=>b.classList.remove('in'));

  try{
    const data=await apiFetch('/api/analyze',{text,model:'best',request_id:requestId},signal);
    paintProgress('analysis',100,'Analysis complete');
    await progressBeat();
    _currentResult=data;
    if(skel)skel.style.display='none';
    if(content)content.style.display='';

    const sLabel=data.sentiment.label, eLabel=data.emotion.label;
    const sConf=data.sentiment.confidence, eConf=data.emotion.confidence;

    $('s-label').textContent=sLabel.charAt(0).toUpperCase()+sLabel.slice(1);
    $('e-label').textContent=eLabel.charAt(0).toUpperCase()+eLabel.slice(1);
    $('s-conf').textContent=`${(sConf*100).toFixed(1)}% confidence`;
    $('e-conf').textContent=`${(eConf*100).toFixed(1)}% confidence`;
    $('s-prog').style.width=`${(sConf*100).toFixed(1)}%`;
    $('e-prog').style.width=`${(eConf*100).toFixed(1)}%`;

    const lc=$('flag-low-conf'), adj=$('flag-adjusted');
    if(lc)  lc.style.display=data.low_confidence?'':'none';
    if(adj) adj.style.display=data.adjusted?'':'none';

    loadEmoji($('emotion-emoji'),eLabel);

    if(typeof Chart!=='undefined'){
      buildSentimentDoughnut(data.sentiment.probabilities);
      buildEmotionBars(data.emotion.probabilities);
    }
    setWiMode('sentiment');

    histAdd({text,sentiment:sLabel,emotion:eLabel,ts:Date.now()});
    renderHistory(reopenFromHistory);
    stagger(document.querySelectorAll('.rblock'));

    document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el=>{
      if(typeof bootstrap!=='undefined') new bootstrap.Tooltip(el,{trigger:'hover'});
    });

  }catch(err){
    if(err.name==='AbortError'||err.status===409||_userStoppedRequestIds.has(requestId)){
      if(skel)skel.style.display='none';if(wrap)wrap.style.display='none';
      if(_userStoppedRequestIds.has(requestId))showToast('Analysis stopped.');
      _userStoppedRequestIds.delete(requestId);
      return;
    }
    if(skel)skel.style.display='none'; if(wrap)wrap.style.display='none';
    const d=err.data;
    if(d&&d.reason) showValMsg(d.message||'Invalid input',d.tip||'Please enter an English review.');
    else showValMsg('Something went wrong',err.message||'Please try again.');
  }finally{
    stopProgress();
    if(_activeRequestId===requestId){
      _activeRequestId='';_activeRequestKind='';
      if(stopBtn){stopBtn.style.display='none';stopBtn.disabled=false;stopBtn.textContent='Stop';}
      if(btn){btn.classList.remove('loading');btn.disabled=false;}
    }
  }
}

function reopenFromHistory(item){
  const ta=$('review-input');
  if(ta){ta.value=item.text;ta.dispatchEvent(new Event('input'));}
  document.getElementById('analyzer')?.scrollIntoView({behavior:'smooth'});
  setTimeout(doAnalyze,300);
}

async function sendFeedback(cs,ce){
  if(!_currentResult) return;
  const payload={text:_currentResult.text,predicted_sentiment:_currentResult.sentiment?.label,correct_sentiment:cs||null,predicted_emotion:_currentResult.emotion?.label,correct_emotion:ce||null};
  try{
    const fb=JSON.parse(localStorage.getItem('rs-feedback')||'[]');
    fb.unshift({...payload,ts:Date.now()});if(fb.length>50)fb.length=50;
    localStorage.setItem('rs-feedback',JSON.stringify(fb));
  }catch(_){}
  fetch('/api/feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}).catch(()=>{});
}

/* ══ BATCH ══════════════════════════════════════════════════ */
let _batchData=null,_batchSortCol=null,_batchSortAsc=true,_batchFilter='',_batchSChart=null;

function initBatch(){
  const ta=$('batch-input'), lc=$('batch-line-count'), fileIn=$('batch-file');
  const analyzeBtn=$('batch-btn'), clearBtn=$('batch-clear'), stopBtn=$('batch-stop'), filterIn=$('batch-filter'), dlBtn=$('batch-dl');
  if(!ta) return;

  ta.addEventListener('input',()=>{
    const lines=ta.value.split('\n').filter(l=>l.trim()).length;
    if(lc)lc.textContent=`${lines} line${lines!==1?'s':''}`;
  });

  fileIn&&fileIn.addEventListener('change',e=>{
    const file=e.target.files[0]; if(!file) return;
    if(file.name.endsWith('.csv')&&typeof Papa!=='undefined'){
      Papa.parse(file,{complete:res=>{ta.value=res.data.flat().filter(s=>s&&s.trim()).join('\n');ta.dispatchEvent(new Event('input'));}});
    }else{
      const r=new FileReader(); r.onload=ev=>{ta.value=ev.target.result;ta.dispatchEvent(new Event('input'));};r.readAsText(file);
    }
    fileIn.value='';
  });

  analyzeBtn&&analyzeBtn.addEventListener('click',doBatch);
  stopBtn&&stopBtn.addEventListener('click',()=>stopActiveRequest('batch'));
  clearBtn&&clearBtn.addEventListener('click',()=>{ta.value='';ta.dispatchEvent(new Event('input'));$('batch-results').style.display='none';});

  document.querySelectorAll('#batch-table th[data-col]').forEach(th=>{
    th.addEventListener('click',()=>{
      const col=th.dataset.col;
      if(_batchSortCol===col)_batchSortAsc=!_batchSortAsc;else{_batchSortCol=col;_batchSortAsc=true;}
      renderBatchTable();
    });
  });
  filterIn&&filterIn.addEventListener('input',()=>{_batchFilter=filterIn.value.toLowerCase();renderBatchTable();});
  dlBtn&&dlBtn.addEventListener('click',downloadBatchCSV);
}

async function doBatch(){
  const ta=$('batch-input'), btn=$('batch-btn');
  const texts=(ta?.value||'').split('\n').map(l=>l.trim()).filter(Boolean);
  if(!texts.length){showToast('No reviews to analyze.');return;}
  if(texts.length>200){showToast('Maximum 200 reviews.');return;}
  if(btn){btn.classList.add('loading');btn.disabled=true;}
  const signal=abortPrev(),requestId=makeRequestId(),progress=$('batch-progress'),stopBtn=$('batch-stop');
  _activeRequestId=requestId;_activeRequestKind='batch';
  if(stopBtn){stopBtn.style.display='';stopBtn.disabled=false;stopBtn.textContent='Stop';}
  if(progress)progress.style.display='';
  $('batch-results').style.display='none';
  paintProgress('batch',0,'Preparing batch…');
  const stopProgress=watchRequestProgress('batch',requestId,signal);
  try{
    const data=await apiFetch('/api/batch',{texts,model:'best',request_id:requestId},signal);
    paintProgress('batch',100,'All reviews complete');
    await progressBeat();
    if(progress)progress.style.display='none';
    _batchData=data; renderBatchResults(data);
  }catch(err){
    if(err.name==='AbortError'||err.status===409||_userStoppedRequestIds.has(requestId)){
      if(progress)progress.style.display='none';
      if(_userStoppedRequestIds.has(requestId))showToast('Batch analysis stopped.');
      _userStoppedRequestIds.delete(requestId);
      return;
    }
    if(progress)progress.style.display='none';
    showToast(err.message||'Batch failed.');
  }finally{
    stopProgress();
    if(_activeRequestId===requestId){
      _activeRequestId='';_activeRequestKind='';
      if(stopBtn){stopBtn.style.display='none';stopBtn.disabled=false;stopBtn.textContent='Stop';}
      if(btn){btn.classList.remove('loading');btn.disabled=false;}
    }
  }
}

function renderBatchResults(data){
  const agg=data.aggregates, wrap=$('batch-results');
  if(!wrap) return; wrap.style.display='';

  const stats=$('batch-stats');
  if(stats) stats.innerHTML=`
    <div class="b-stat"><span class="b-stat-val">${agg.total}</span><span class="b-stat-lbl">Total</span></div>
    <div class="b-stat"><span class="b-stat-val">${agg.valid}</span><span class="b-stat-lbl">Valid</span></div>
    <div class="b-stat"><span class="b-stat-val">${agg.rejected}</span><span class="b-stat-lbl">Rejected</span></div>
    <div class="b-stat"><span class="b-stat-val">${(agg.average_confidence*100).toFixed(0)}%</span><span class="b-stat-lbl">Avg confidence</span></div>`;

  if(typeof Chart!=='undefined'){
    const canvas=$('batch-s-chart');
    if(_batchSChart){_batchSChart.destroy();}
    const sd=agg.sentiment_distribution, sLabels=Object.keys(sd), sVals=Object.values(sd);
    const maxIdx=sVals.indexOf(Math.max(...sVals));
    _batchSChart=new Chart(canvas,{
      type:'doughnut',
      data:{labels:sLabels,datasets:[{data:sVals,backgroundColor:sLabels.map((_,i)=>i===maxIdx?AC:AC22),borderWidth:0,hoverOffset:7}]},
      options:{responsive:true,plugins:{legend:{position:'bottom',labels:{color:TX_M,font:{family:'Montserrat',size:11},padding:10,boxWidth:10}},tooltip:{...TOOLTIP_DEFAULTS,callbacks:{label:c=>`${c.label}: ${c.parsed}`}}}},
    });
  }

  const eBars=$('batch-e-bars');
  if(eBars){
    eBars.innerHTML='';
    const ed=agg.emotion_distribution, vals=Object.values(ed), maxV=Math.max(...vals)||1;
    Object.entries(ed).forEach(([lbl,v])=>{
      eBars.insertAdjacentHTML('beforeend',`<div class="hbar-item"><span class="hbar-lbl">${esc(lbl)}</span><div class="hbar-track"><div class="hbar-fill${v===maxV?' chosen':''}" style="width:${(v/maxV*100).toFixed(0)}%"></div></div><span class="hbar-val">${v}</span></div>`);
    });
  }

  const valids=data.results.filter(r=>r.valid);
  renderTopList($('top-pos'),[...valids].filter(r=>r.sentiment?.label==='positive').sort((a,b)=>b.sentiment.confidence-a.sentiment.confidence).slice(0,5));
  renderTopList($('top-neg'),[...valids].filter(r=>r.sentiment?.label==='negative').sort((a,b)=>b.sentiment.confidence-a.sentiment.confidence).slice(0,5));

  const rejected=data.results.filter(r=>!r.valid);
  const rejWrap=$('rejected-wrap'),rejTbody=$('rej-tbody');
  if(rejWrap&&rejTbody){
    rejWrap.style.display=rejected.length?'':'none';
    rejTbody.innerHTML='';
    rejected.forEach((r,i)=>{ rejTbody.insertAdjacentHTML('beforeend',`<tr><td>${i+1}</td><td class="cell-txt">${esc(r.text)}</td><td>${esc(r.message||r.reason||'')}</td></tr>`); });
  }
  renderBatchTable();
}

function renderTopList(el,items){
  if(!el) return; el.innerHTML='';
  if(!items.length){el.innerHTML='<p class="hint-text">None.</p>';return;}
  items.forEach(r=>{
    el.insertAdjacentHTML('beforeend',`<div class="hbar-item" style="margin-bottom:4px"><span class="hbar-lbl" style="font-size:.7rem;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(r.text.slice(0,22))}…</span><div class="hbar-track"><div class="hbar-fill chosen" style="width:${(r.sentiment.confidence*100).toFixed(0)}%"></div></div><span class="hbar-val">${(r.sentiment.confidence*100).toFixed(0)}%</span></div>`);
  });
}

function renderBatchTable(){
  if(!_batchData) return;
  const tbody=$('batch-tbody'); if(!tbody) return;
  let rows=[..._batchData.results];
  if(_batchFilter) rows=rows.filter(r=>r.text.toLowerCase().includes(_batchFilter)||(r.sentiment?.label||'').includes(_batchFilter)||(r.emotion?.label||'').includes(_batchFilter));
  if(_batchSortCol){
    rows.sort((a,b)=>{
      let va,vb;
      if(_batchSortCol==='idx'){va=_batchData.results.indexOf(a);vb=_batchData.results.indexOf(b);}
      else if(_batchSortCol==='text'){va=a.text;vb=b.text;}
      else if(_batchSortCol==='sentiment'){va=a.sentiment?.label||'';vb=b.sentiment?.label||'';}
      else if(_batchSortCol==='emotion'){va=a.emotion?.label||'';vb=b.emotion?.label||'';}
      else if(_batchSortCol==='confidence'){va=a.sentiment?.confidence||0;vb=b.sentiment?.confidence||0;}
      if(typeof va==='number')return _batchSortAsc?va-vb:vb-va;
      return _batchSortAsc?String(va).localeCompare(String(vb)):String(vb).localeCompare(String(va));
    });
  }
  tbody.innerHTML='';
  rows.forEach(r=>{
    const idx=_batchData.results.indexOf(r)+1;
    if(!r.valid){
      tbody.insertAdjacentHTML('beforeend',`<tr class="rejected-row"><td>${idx}</td><td class="cell-txt">${esc(r.text)}</td><td>N/A</td><td>N/A</td><td>N/A</td><td><span style="color:var(--tx-f)">Rejected</span></td></tr>`);
    }else{
      tbody.insertAdjacentHTML('beforeend',`<tr>
        <td>${idx}</td><td class="cell-txt">${esc(r.text)}</td>
        <td style="text-transform:capitalize">${esc(r.sentiment.label)}</td>
        <td style="text-transform:capitalize">${esc(r.emotion.label)}</td>
        <td>${(r.sentiment.confidence*100).toFixed(1)}%</td>
        <td style="color:var(--ac)">Valid</td></tr>`);
    }
  });
}

function downloadBatchCSV(){
  if(!_batchData){showToast('No data to download.');return;}
  const rows=[['#','Text','Sentiment','Sentiment Confidence','Emotion','Emotion Confidence','Status']];
  _batchData.results.forEach((r,i)=>{
    if(r.valid)rows.push([i+1,`"${r.text.replace(/"/g,'""')}"`,r.sentiment.label,(r.sentiment.confidence*100).toFixed(1)+'%',r.emotion.label,(r.emotion.confidence*100).toFixed(1)+'%','Valid']);
    else rows.push([i+1,`"${r.text.replace(/"/g,'""')}"`,r.message||r.reason,'','','','Rejected']);
  });
  const csv=rows.map(r=>r.join(',')).join('\n');
  const blob=new Blob([csv],{type:'text/csv'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);a.download='reviewsense-batch.csv';a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}

/* ══ ORBS (inject into DOM) ═════════════════════════════════ */
function injectOrbs(){
  ['orb orb-1','orb orb-2','orb orb-3'].forEach(cls=>{
    const d=document.createElement('div');d.className=cls;document.body.appendChild(d);
  });
}

/* ══ INIT ════════════════════════════════════════════════════ */
function init(){
  injectOrbs();
  initScrollReveal();
  initPreviewCycle();
  initAnalyzer();
  initBatch();
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el=>{
    if(typeof bootstrap!=='undefined') new bootstrap.Tooltip(el,{trigger:'hover'});
  });
}

if(document.readyState==='complete') init();
else window.addEventListener('load',init);
