(() => {
  'use strict';
  const tv = new URLSearchParams(location.search).get('tv') === '1' || /LumeTV/.test(navigator.userAgent);
  const $ = selector => document.querySelector(selector);
  if (tv) document.documentElement.classList.add('tv-mode');

  const visible = el => !el.matches(':disabled,[aria-disabled="true"],.skip-link') &&
    !el.closest('[hidden],[inert]') && el.getClientRects().length && getComputedStyle(el).visibility === 'visible';
  const textField = el => el.matches('textarea,input:not([type="range"],[type="file"],[type="checkbox"],[type="radio"],[type="button"],[type="submit"])');
  const activeDialog = () => [...document.querySelectorAll('dialog[open]')].at(-1);
  const settingsOpen = () => $('#player-dialog').open && !$('#player-settings').hidden;
  const stripSelector = '.media-row,.platform-row,.hero-actions,.hero-dots,.player-center';
  let adjusting = null, lastContent = null;

  function controls() {
    const root = activeDialog() || document;
    const scope = root.id === 'player-dialog' && settingsOpen() ? $('#player-settings') : root;
    return [...scope.querySelectorAll('button,a[href],input,select,textarea,[tabindex="0"]')].filter(visible);
  }

  function focusControl(target) {
    if (textField(target) && !target.readOnly) {
      target.readOnly = true;
      target.addEventListener('blur',() => { target.readOnly = false; },{once:true});
    }
    target.focus({preventScroll:true});
    target.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
  }

  function stopAdjusting(keepFocus = false) {
    const previous = adjusting;
    if (!previous) return false;
    adjusting = null;
    previous.removeAttribute('data-tv-adjusting');
    $('#tv-remote-hint')?.remove();
    if (keepFocus && textField(previous) && document.activeElement === previous) {
      previous.blur();
      focusControl(previous);
    }
    return true;
  }

  function startAdjusting(control) {
    adjusting = control;
    control.setAttribute('data-tv-adjusting','');
    if (textField(control)) {
      control.blur();
      control.focus({preventScroll:true});
      control.click();
      return;
    }
    const hint = document.createElement('div');
    hint.id = 'tv-remote-hint';
    hint.setAttribute('role','status');
    const action = control.id === 'video-seek' ? 'Salta di 10 secondi' : control.id === 'video-volume' ? 'Regola il volume' : 'Cambia opzione';
    hint.textContent = `${action} con ← → · OK per confermare`;
    (activeDialog() || document.body).append(hint);
  }

  function adjust(control, step) {
    if (control.id === 'video-seek') {
      $(`[data-seek="${step * 10}"]`).click();
    } else if (control.matches('input[type="range"]')) {
      step > 0 ? control.stepUp() : control.stepDown();
      control.dispatchEvent(new Event('input',{bubbles:true}));
    } else {
      const options = [...control.options].filter(option => !option.disabled && !option.closest('optgroup[disabled]'));
      const index = options.indexOf(control.selectedOptions[0]);
      const next = options[index + step];
      if (next) {
        control.selectedIndex = next.index;
        control.dispatchEvent(new Event('change',{bubbles:true}));
      }
    }
  }

  function directionalTarget(current, candidates, key) {
    const horizontal = key === 'ArrowLeft' || key === 'ArrowRight';
    const sign = key === 'ArrowLeft' || key === 'ArrowUp' ? -1 : 1;
    const strip = current.closest(stripSelector);
    const rail = current.closest('.rail');
    if (rail && key === 'ArrowRight' && candidates.includes(lastContent)) {
      const previous = lastContent.getBoundingClientRect();
      if (previous.bottom > 0 && previous.top < innerHeight) return lastContent;
    }

    if ($('#player-dialog').open && !settingsOpen() && !activeDialog()?.matches('#action-dialog')) {
      const areas = ['.player-top','.player-center','#next-episode','#video-seek'];
      const index = areas.findIndex(area => current.closest(area));
      if (index >= 0) {
        if (horizontal) {
          candidates = candidates.filter(candidate => candidate.closest(areas[index]));
        } else {
          for (let i = index + sign; i >= 0 && i < areas.length; i += sign) {
            const row = candidates.filter(candidate => candidate.closest(areas[i]));
            if (row.length) {
              if (i === 1) return $('#video-play');
              if (i === 0) return row.includes($('#player-options')) ? $('#player-options') : row[0];
              return row[0];
            }
          }
          return undefined;
        }
      }
    }
    const rect = current.getBoundingClientRect();
    const x = rail && horizontal ? rect.left + 30 : rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    let best, score = Infinity;
    for (const candidate of candidates) {
      if (candidate === current) continue;
      if (rail && !horizontal && !rail.contains(candidate)) continue;
      if (rail && horizontal && rail.contains(candidate)) continue;
      if (!rail && horizontal && candidate.closest('.rail')) continue;
      const otherStrip = candidate.closest(stripSelector);
      if (horizontal && strip && strip !== otherStrip && !(sign < 0 && candidate.closest('.rail'))) continue;
      const box = candidate.getBoundingClientRect();
      if (!horizontal && otherStrip && otherStrip !== strip) {
        const viewport = otherStrip.getBoundingClientRect();
        if (box.right <= viewport.left || box.left >= viewport.right) continue;
      }
      if (rail && (box.bottom <= 0 || box.top >= innerHeight)) continue;
      const dx = box.left + box.width / 2 - x, dy = box.top + box.height / 2 - y;
      const forward = (horizontal ? dx : dy) * sign;
      if (forward <= 4) continue;
      const gap = horizontal
        ? Math.max(rect.top - box.bottom, box.top - rect.bottom, 0)
        : Math.max(rect.left - box.right, box.left - rect.right, 0);
      const distance = forward + gap * 5 + Math.abs(horizontal ? dy : dx) / 3;
      if (distance < score) { best = candidate; score = distance; }
    }
    if (!best && !rail && key === 'ArrowLeft') {
      return candidates.find(candidate => candidate.matches('.rail-link[aria-current="page"]'));
    }
    return best;
  }

  window.lumeBack = () => {
    const active = activeDialog();
    if (stopAdjusting(true)) return true;
    if (active?.id === 'player-dialog' && settingsOpen()) {
      $('#player-options').click();
      $('#player-options').focus({preventScroll:true});
      return true;
    }
    if (active) {
      if (active.classList.contains('cloud-access')) return true;
      active.querySelector('[data-close]')?.click();
      return true;
    }
    if (document.body.dataset.route === 'search') {
      $('#search-back').click();
      return true;
    }
    if (document.querySelector('[data-nav="home"][aria-current="page"]')) return false;
    document.querySelector('[data-nav="home"]')?.click();
    return true;
  };

  if (tv) {
    window.lumeTVFocus = focusControl;
    document.addEventListener('focusin',event => {
      if (adjusting && event.target !== adjusting) stopAdjusting();
      if (!activeDialog() && event.target.closest('#content') && event.target.matches('button,a[href],input,select')) {
        lastContent = event.target;
      }
    });
    document.addEventListener('keydown',event => {
      const key = event.key === 'Unidentified'
        ? ({13:'Enter',19:'ArrowUp',20:'ArrowDown',21:'ArrowLeft',22:'ArrowRight',23:'Enter',37:'ArrowLeft',38:'ArrowUp',39:'ArrowRight',40:'ArrowDown'})[event.keyCode]
        : event.key;
      const ok = ['Enter','Accept','Select','OK'].includes(key);
      const back = ['Escape','GoBack','BrowserBack','Backspace'].includes(key);
      const arrows = ['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'];
      const current = document.activeElement;
      const consume = () => { event.preventDefault(); event.stopImmediatePropagation(); };
      if (adjusting && adjusting !== current) stopAdjusting();
      if (back && (key !== 'Backspace' || !textField(current) || current.readOnly)) {
        if (window.lumeBack()) consume();
        return;
      }
      if (key === 'MediaPlayPause' && $('#player-dialog').open) {
        $('#video-play').click();
        consume();
        return;
      }
      if (!ok && !arrows.includes(key)) return;
      if (current === $('#video')) {
        if (ok) $('#video-play').click();
        else if (key === 'ArrowLeft' || key === 'ArrowRight') {
          $(key === 'ArrowLeft' ? '[data-seek="-10"]' : '[data-seek="10"]').click();
        } else focusControl($('#video-play'));
        consume();
        return;
      }
      if (ok && (current.matches('input[type="range"],select') || textField(current) && current.readOnly)) {
        if (adjusting) stopAdjusting(true);
        else startAdjusting(current);
        consume();
        return;
      }
      if (ok) {
        if (key !== 'Enter' && current.matches('button,a[href]')) {
          current.click();
          consume();
        }
        return;
      }
      if (textField(current) && !current.readOnly) return;
      if (adjusting) {
        if (key === 'ArrowLeft' || key === 'ArrowRight') {
          adjust(adjusting,key === 'ArrowLeft' ? -1 : 1);
          consume();
          return;
        }
        stopAdjusting();
      }
      const candidates = controls();
      const target = candidates.includes(current)
        ? directionalTarget(current,candidates,key)
        : candidates.find(candidate => candidate.matches('[data-start-title]')) || candidates[0];
      if (target) focusControl(target);
      consume();
    },true);
  }
  if ('serviceWorker' in navigator && window.isSecureContext) navigator.serviceWorker.register('/sw.js').catch(()=>{});
})();
