function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

function showToast(message, type='') {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }
  const t = document.createElement('div');
  t.className = 'toast' + (type ? ' ' + type : '') ;
  t.textContent = message;
  container.appendChild(t);
  setTimeout(() => { t.remove(); }, 5000);
}

function showModal(message, onConfirm, onCancel) {
  const modal = document.getElementById('confirm-modal');
  const msg = document.getElementById('confirm-modal-msg');
  const yes = document.getElementById('confirm-yes');
  const no = document.getElementById('confirm-no');
  msg.textContent = message;
  modal.style.display = 'block';
  function cleanup() {
    modal.style.display = 'none';
    yes.removeEventListener('click', yesHandler);
    no.removeEventListener('click', noHandler);
  }
  function yesHandler(e) { cleanup(); if (onConfirm) onConfirm(); }
  function noHandler(e) { cleanup(); if (onCancel) onCancel(); }
  yes.addEventListener('click', yesHandler);
  no.addEventListener('click', noHandler);
}

function postRelease(url, onSuccess, onError, onFinally) {
  const csrftoken = getCookie('csrftoken');
  fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'X-CSRFToken': csrftoken,
      'Accept': 'application/json',
      'X-Requested-With': 'XMLHttpRequest'
    }
  }).then(r => {
    if (!r.ok) throw r;
    return r.json();
  }).then(data => {
    if (onSuccess) onSuccess(data);
  }).catch(err => {
    if (onError) {
      if (err.json) {
        err.json().then(j => onError(j));
      } else {
        onError({message: 'Request failed'});
      }
    }
  }).finally(() => {
    if (onFinally) onFinally();
  });
}

function attachReleaseButtons() {
  document.querySelectorAll('.release-btn').forEach(function(btn) {
    btn.addEventListener('click', function(e) {
      e.preventDefault();
      const examId = btn.getAttribute('data-exam-id');
      const url = btn.getAttribute('data-url');
      showModal('Сгенерировать отчёты для экзамена #' + examId + '?', function() {
        btn.classList.add('loading');
        const spinner = document.createElement('span');
        spinner.className = 'spinner';
        if (!btn.querySelector('.spinner')) btn.appendChild(spinner);
        const prev = btn.innerHTML;
        btn.querySelector('.spinner').style.display = 'inline-block';
        postRelease(url, function(data) {
          const badge = document.getElementById('reports-badge-' + examId);
          if (data.released) {
            badge.textContent = 'Released (' + (data.reports_created || 0) + ')';
            badge.className = 'badge badge-success';
            showToast(data.message || 'Reports released', 'success');
          } else {
            badge.textContent = 'Pending (' + (data.reports_created || 0) + ')';
            badge.className = 'badge';
            showToast(data.message || 'No reports created');
          }
        }, function(err) {
          showToast('Error: ' + (err && err.message ? err.message : 'Release failed'), 'error');
        }, function() {
          btn.classList.remove('loading');
          const s = btn.querySelector('.spinner'); if (s) s.remove();
        });
      }, function() {
        // cancelled
      });
    });
  });
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', attachReleaseButtons);
} else {
  attachReleaseButtons();
}