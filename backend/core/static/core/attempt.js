function formatTime(s){
  const m = Math.floor(s/60); const sec = s%60; return m+':'+String(sec).padStart(2,'0');
}

function initAttemptTimer(attemptId, remaining){
  const timeEl = document.getElementById('time-val');
  let r = remaining;
  timeEl.textContent = r;
  const btn = document.getElementById('submit-btn');
  const interval = setInterval(()=>{
    r = r - 1;
    if(r < 0){
      clearInterval(interval);
      timeEl.textContent = '0';
      btn.disabled = true;
      alert('Time is up — attempt will be finalized on server');
      return;
    }
    timeEl.textContent = r;
  }, 1000);

  btn.addEventListener('click', ()=>{
    if(btn.disabled) return;
    const form = document.getElementById('answers-form');
    const data = {};
    document.querySelectorAll('.question').forEach(qel=>{
      const qid = qel.dataset.id;
      const checked = form.querySelector('input[name="q_'+qid+'"]:checked');
      if(checked) data[qid]=checked.value;
    });
    fetch(`/attempts/${attemptId}/submit/`, {
      method: 'POST',
      headers: {'Content-Type':'application/json','X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value},
      body: JSON.stringify({answers: data})
    }).then(r=>r.json().then(payload=>({status:r.status, payload})))
      .then(({status,payload})=>{
        if(status===200){
          alert('Submitted. Score: '+payload.score);
          location.reload();
        } else {
          alert('Error: '+(payload.detail||JSON.stringify(payload)));
          if(payload.detail && payload.detail.includes('Attempt already finished')) location.reload();
        }
      });
  });
}
