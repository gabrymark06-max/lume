(() => {
  'use strict';
  const frame = document.querySelector('#video-frame');
  const video = document.querySelector('#video');
  const dialog = document.querySelector('#player-dialog');
  const bar = frame?.querySelector('.player-chrome');
  const options = frame?.querySelector('#player-options');
  const settings = frame?.querySelector('#player-settings');
  if (!frame || !video || !dialog || !bar) return;
  let timer, editingSelect = false, dragging = false;
  const tv = () => document.documentElement.classList.contains('tv-mode');
  const active = () => dialog.open;
  const hidden = () => frame.classList.contains('controls-hidden');

  const canHide = () => active() && !video.paused && !video.ended && !video.seeking && !editingSelect && !dragging &&
    settings.hidden && !frame.classList.contains('media-failed') && !bar.querySelector('[data-tv-adjusting]');
  function schedule() {
    clearTimeout(timer);
    if (!canHide()) return;
    timer = setTimeout(() => {
      if (!canHide()) return;
      // Evita di lasciare un pulsante invisibile selezionato dal telecomando.
      if (bar.contains(document.activeElement)) video.focus({preventScroll:true});
      bar.setAttribute('aria-hidden','true');
      bar.inert = true;
      frame.classList.add('controls-hidden');
    },3000);
  }
  function show() {
    frame.classList.remove('controls-hidden');
    bar.removeAttribute('aria-hidden');
    bar.inert = false;
    schedule();
  }
  function showSettings(open, restoreFocus = false) {
    settings.hidden = !open;
    options.setAttribute('aria-expanded',String(open));
    if (restoreFocus) options.focus({preventScroll:true});
    show();
  }
  options.addEventListener('click',() => {
    const open = settings.hidden;
    showSettings(open);
    if (open && tv()) settings.querySelector('#video-mute').focus({preventScroll:true});
  });
  document.addEventListener('click',event => {
    if (!settings.hidden && !settings.contains(event.target) && !options.contains(event.target)) showSettings(false);
  },true);
  for (const name of ['play','playing','pause','ended','loadedmetadata','seeking','seeked']) video.addEventListener(name,show);
  for (const name of ['pointermove','pointerdown','click','touchstart']) frame.addEventListener(name,show,{passive:true});
  frame.addEventListener('focusin',show);
  frame.addEventListener('lume-player-error',show);
  bar.addEventListener('pointerdown',event => {
    if (event.target.closest('select')) editingSelect = true;
    if (event.target.matches('input[type="range"]')) dragging = true;
    schedule();
  });
  document.addEventListener('pointerup',() => {dragging=false;schedule();});
  document.addEventListener('pointercancel',() => {dragging=false;schedule();});
  bar.addEventListener('change',() => {editingSelect=false;show();});
  bar.addEventListener('focusout',() => {editingSelect=false;schedule();});
  document.addEventListener('keydown',event => {
    if (!active() || document.querySelector('#action-dialog[open]')) return;
    const wasHidden = hidden();
    if (!tv() && event.target.matches('select') && ['Enter',' '].includes(event.key)) editingSelect=true;
    if (event.key === 'Escape') {
      editingSelect = false;
      if (!tv() && !settings.hidden) {
        showSettings(false,true);
        event.preventDefault();
        event.stopImmediatePropagation();
        return;
      }
    }
    show();
    if (tv()) queueMicrotask(schedule);
    if (tv() && wasHidden && ['Enter','ArrowDown','ArrowUp'].includes(event.key)) {
      document.querySelector('#video-play')?.focus({preventScroll:true});
      event.preventDefault();event.stopImmediatePropagation();
    }
  },true);
  dialog.addEventListener('close',() => {clearTimeout(timer);editingSelect=false;dragging=false;settings.hidden=true;options.setAttribute('aria-expanded','false');frame.classList.remove('controls-hidden');bar.inert=false;bar.removeAttribute('aria-hidden');});
  document.addEventListener('fullscreenchange',show);
})();
