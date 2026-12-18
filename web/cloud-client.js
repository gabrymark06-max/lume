(() => {
  'use strict';
  if (!window.LUME_CLOUD) return;
  const storageKey = 'lume-cloud-state-v1';
  let state = {};
  try { state = JSON.parse(localStorage.getItem(storageKey) || '{}'); } catch { /* Stato iniziale vuoto. */ }
  let queue = Promise.resolve(), readyPromise;
  const auth = async () => {
    const response = await fetch('/api/session', {cache:'no-store'});
    if (!response.ok) throw new Error('Il servizio online non è disponibile. Riprova tra poco.');
    const session = await response.json();
    if (session.authenticated) return;
    await new Promise(resolve => {
      const overlay = document.createElement('dialog');
      overlay.className = 'cloud-access';
      overlay.setAttribute('aria-labelledby','cloud-title');
      overlay.innerHTML = '<form><div class="cloud-mark">L</div><p class="eyebrow">LA TUA VIDEOTECA, OVUNQUE</p><h1 id="cloud-title">Entra in Lume</h1><p>Inserisci il tuo codice privato per usare Lume su questo dispositivo.</p><label for="cloud-code">Codice di accesso</label><input id="cloud-code" type="password" autocomplete="current-password" required maxlength="100"><p id="cloud-error" role="alert" hidden></p><button class="button" type="submit">Entra</button><p class="form-note">Continua a guardare e avanzamento si sincronizzano tra i dispositivi dello stesso profilo.</p></form>';
      document.body.append(overlay); overlay.showModal();
      overlay.addEventListener('cancel', e => e.preventDefault());
      overlay.querySelector('input').focus();
      overlay.querySelector('form').onsubmit = async event => {
        event.preventDefault();
        const button = overlay.querySelector('button'), error = overlay.querySelector('#cloud-error');
        button.disabled = true; error.hidden = true;
        try {
          const response = await fetch('/api/session',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:overlay.querySelector('input').value})});
          const result = await response.json();
          if (!response.ok) throw new Error(result.error || 'Accesso non riuscito.');
          overlay.close(); overlay.remove(); resolve();
        } catch (failure) { error.textContent = failure.message; error.hidden = false; }
        finally { button.disabled = false; }
      };
    });
  };
  const ready = () => readyPromise ||= auth();
  const request = (path, data, method) => {
    const task = queue.then(async () => {
      await ready();
      const response = await send(path,data,method);
      if (response.status === 401) { readyPromise = null; await ready(); return requestRetry(path,data,method); }
      return consume(response);
    });
    queue = task.catch(() => {});
    return task;
  };
  async function requestRetry(path,data,method) {
    return consume(await send(path,data,method));
  }
  // Nell'app Android le pagine che Cloudflare nega a Vercel le scarica il dispositivo (risposta 409).
  const relay = typeof window.LumeNative?.fetchPage === 'function';
  const waiting = new Map();
  let nextPage = 0;
  window.__lumePage = (id,page) => { waiting.get(id)?.(page); waiting.delete(id); };
  const nativePage = need => new Promise(resolve => {
    const id = ++nextPage;
    waiting.set(id,resolve);
    window.LumeNative.fetchPage(id,need.url,JSON.stringify(need.headers || {}));
  });
  async function send(path,data,method) {
    const pages = {};
    for (let round = 0; round < 6; round++) {
      const response = await fetch('/api/cloud',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({path,method:method || (data === undefined ? 'GET' : 'POST'),data:data || {},state,...(relay ? {relay:true,pages} : {})})});
      if (response.status !== 409 || !relay) return response;
      const need = ((await response.json()).need || []).filter(item => !(item.url in pages));
      if (!need.length) break;
      await Promise.all(need.map(async item => { pages[item.url] = await nativePage(item); }));
    }
    throw new Error('La sorgente nega l’accesso anche dal dispositivo. Riprova più tardi o prova un altro canale.');
  }
  async function consume(response) {
    let envelope;
    try { envelope = await response.json(); } catch { throw new Error('Il servizio online ha interrotto la richiesta. Riprova.'); }
    if (!response.ok) throw new Error(envelope.result?.error || envelope.error || 'Richiesta non riuscita.');
    if (envelope.state) {
      state = envelope.state;
      try { localStorage.setItem(storageKey,JSON.stringify(state)); }
      catch { throw new Error('Memoria del dispositivo piena: esporta il backup prima di continuare.'); }
    }
    return envelope.result;
  }
  function setWatching(progress, history) {
    state.progress = progress;
    state.history = history;
    const profile = state.profiles?.find(item => item.id === state.active_profile);
    if (profile?.data) Object.assign(profile.data,{progress,history});
    localStorage.setItem(storageKey,JSON.stringify(state));
  }
  window.LumeCloud = {ready,request,setWatching};
  document.documentElement.classList.add('cloud-mode');
  const footer = document.querySelector('.app-footer');
  if (footer) footer.textContent = 'Lume · La tua videoteca online. App indipendente, non affiliata a Veezie.st.';
})();
