'use strict';

const $ = (id) => document.getElementById(id);
const make = (tag, className, text) => Object.assign(document.createElement(tag), { className: className || '', textContent: text || '' });
const button = (cls, label, action) => {
  const b = make('button', cls, label);
  b.type = 'button';
  b.addEventListener('click', action);
  return b;
};

const GUEST_KEY = 'anilingo.v2.guest';
const SESSION_CACHE_KEY = 'anilingo.cached.session';
const draftKey = phone => 'anilingo.unsynced.' + phone;
const SERIES_KEY = 'anilingo.study.series';

let resendTimer = 0;
let pendingPhone = '';
let pendingRegion = 'IN';
let backendReachable = location.protocol === 'http:' || location.protocol === 'https:';

let authUser = null; // { phone, maskedPhone, displayName, words, clip, authMode } or null for guest
let profileData = { words: [], clip: '' };
let currentWord = '';

const glossary = buildGlossary();
// Older on-demand saves contain only a public sentence ID and token index.
// Keep them in sync without attaching their keys to an unrelated new line.
function parseBookmark(key) {
  const match = typeof key === 'string' && /^nd-(solo|demon|death)-([A-Za-z0-9_-]{12}):\d{1,2}$/.exec(key);
  if (!match) return null;
  const names = { solo: 'Solo Leveling', demon: 'Demon Slayer', death: 'Death Note' };
  return { collection: names[match[1]], id: match[2] };
}

/* ---------------- AUTH & SYNC ---------------- */
function setLoginStatus(msg, isOk = false) {
  const el = $('login-status');
  el.textContent = msg || '';
  el.classList.toggle('ok', isOk);
  el.hidden = !msg;
}

async function apiJson(url, options = {}) {
  const resp = await fetch(url, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  let data = {};
  try {
    data = await resp.json();
  } catch {
    data = {};
  }
  if (!resp.ok) {
    const error = new Error(data.detail || `Request failed (${resp.status})`);
    error.status = resp.status;
    throw error;
  }
  return data;
}

function loadGuestProfile() {
  try {
    const p = JSON.parse(localStorage.getItem(GUEST_KEY) || '{}');
    return {
      words: cleanKeys(p.words),
      clip: typeof p.clip === 'string' ? p.clip : '',
    };
  } catch {
    return { words: [], clip: '' };
  }
}

function cacheSession(user, data, pending = false) {
  try {
    // An expired sign-in can be cleared without erasing unsynced study
    // data. Only a fresh sign-in for the same account can recover it.
    if (pending) localStorage.setItem(draftKey(user.phone), JSON.stringify(data));
    else localStorage.removeItem(draftKey(user.phone));
    localStorage.setItem(
      SESSION_CACHE_KEY,
      JSON.stringify({ user: { ...user, words: data.words, clip: data.clip, pending } })
    );
  } catch {}
}

function loadCachedSession() {
  try {
    const raw = JSON.parse(localStorage.getItem(SESSION_CACHE_KEY) || 'null');
    return raw && raw.user && raw.user.phone ? raw.user : null;
  } catch {
    return null;
  }
}

function clearCachedSession() {
  try {
    localStorage.removeItem(SESSION_CACHE_KEY);
  } catch {}
}

function cleanKeys(keys) {
  return Array.isArray(keys)
    ? [...new Set(keys.map(k => glossary.get(k)?.key || (parseBookmark(k) && k)).filter(Boolean))]
    : [];
}

// A quick sequence of swipes/saves must not let a late request overwrite a
// newer position. Keep only the newest pending snapshot for the same account.
let writing = null;
let pendingSave = null;

function changedAccount() {
  if (!authUser) return false;
  const cached = loadCachedSession();
  if (!cached || cached.phone === authUser.phone) return false;
  leaveStudy('Your account changed in another tab. Reload to continue.');
  return true;
}

function saveProfile() {
  if (!authUser) {
    try { localStorage.setItem(GUEST_KEY, JSON.stringify(profileData)); } catch {}
    return;
  }
  if (changedAccount()) return;
  cacheSession(authUser, profileData, true);
  pendingSave = {
    owner: authUser,
    body: JSON.stringify({ ...profileData, expectedPhone: authUser.phone, displayName: authUser.displayName }),
  };
  flushSave();
}

// Sign-out awaits the whole queue, including any newer snapshot recorded
// while a request was in flight. A failed request stays local for retry.
function flushSave() {
  if (!writing && pendingSave && backendReachable && navigator.onLine) {
    writing = writeSnapshots().finally(() => { writing = null; });
  }
  return writing;
}

async function writeSnapshots() {
  while (pendingSave && navigator.onLine && backendReachable) {
    const save = pendingSave;
    pendingSave = null;
    try {
      await apiJson('/api/profile/state', {
        method: 'PUT', body: save.body, keepalive: true, signal: AbortSignal.timeout?.(10000),
      });
      if (authUser === save.owner && !pendingSave && !changedAccount()) cacheSession(authUser, profileData);
    } catch (error) {
      if (authUser !== save.owner) continue;
      if (error.status === 401) {
        if (changedAccount()) return;
        clearCachedSession();
        return leaveStudy('Sign in again with the same number to sync your saved words.');
      }
      if (error.status === 409) return leaveStudy('Your account changed. Reload to continue.');
      if (error.status === 400 || error.status === 422) {
        cacheSession(authUser, profileData, false);
        return;
      }
      if (!pendingSave) {
        pendingSave = save;
        return;
      }
    }
  }
}

function syncSaved() {
  $('saved-count').textContent = profileData.words.length || '';
}

function startResendCountdown(seconds) {
  clearInterval(resendTimer);
  const btn = $('otp-resend');
  let left = Math.max(0, Number(seconds) || 0);
  const tick = () => {
    if (left <= 0) {
      clearInterval(resendTimer);
      btn.disabled = false;
      btn.textContent = 'Resend SMS';
      return;
    }
    btn.disabled = true;
    btn.textContent = `Resend in ${left}s`;
    left -= 1;
  };
  tick();
  resendTimer = setInterval(tick, 1000);
}

$('otp-request-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  setLoginStatus('');
  const rawPhone = $('phone').value.trim();
  const region = $('region').value;
  if (!rawPhone) {
    setLoginStatus('Enter your mobile number to receive a one-time code.');
    $('phone').focus();
    return;
  }
  const sendBtn = $('otp-send');
  sendBtn.disabled = true;
  try {
    const res = await apiJson('/api/auth/request-otp', {
      method: 'POST',
      body: JSON.stringify({ phone: rawPhone, region }),
    });
    pendingPhone = res.phone;
    pendingRegion = region;
    $('otp-masked-phone').textContent = res.maskedPhone || res.phone;
    $('otp-request-form').hidden = true;
    $('otp-verify-form').hidden = false;
    $('otp-code').value = '';
    if (res.sandboxCode) {
      $('sandbox-code').textContent = res.sandboxCode;
      $('sandbox-sms').hidden = false;
      setLoginStatus('Use the test code above to sign in.', true);
    } else {
      $('sandbox-sms').hidden = true;
      setLoginStatus('SMS sent! Enter the 6-digit verification code.', true);
    }
    startResendCountdown(res.retryAfter || 30);
    $('otp-code').focus();
  } catch (err) {
    const msg = err && err.message ? err.message : 'Could not send OTP SMS.';
    setLoginStatus(
      location.protocol === 'file:'
        ? 'SMS OTP needs the Anilingo server (python server.py). You can still continue as guest.'
        : msg
    );
  } finally {
    sendBtn.disabled = false;
  }
});

$('sandbox-fill').addEventListener('click', () => {
  const code = $('sandbox-code').textContent.trim();
  if (code) {
    $('otp-code').value = code;
    $('otp-code').focus();
  }
});

$('otp-change').addEventListener('click', () => {
  clearInterval(resendTimer);
  $('otp-verify-form').hidden = true;
  $('otp-request-form').hidden = false;
  $('sandbox-sms').hidden = true;
  setLoginStatus('');
  $('phone').focus();
});

$('otp-resend').addEventListener('click', async () => {
  if (!pendingPhone) return;
  const resendBtn = $('otp-resend');
  resendBtn.disabled = true;
  setLoginStatus('');
  let startedCountdown = false;
  try {
    const res = await apiJson('/api/auth/request-otp', {
      method: 'POST',
      body: JSON.stringify({ phone: pendingPhone, region: pendingRegion }),
    });
    if (res.sandboxCode) {
      $('sandbox-code').textContent = res.sandboxCode;
      $('sandbox-sms').hidden = false;
      setLoginStatus('New sandbox SMS code generated.', true);
    } else {
      setLoginStatus('New OTP sent via SMS.', true);
    }
    startedCountdown = true;
    startResendCountdown(res.retryAfter || 30);
  } catch (err) {
    setLoginStatus(err.message || 'Could not resend OTP.');
  } finally {
    if (!startedCountdown) resendBtn.disabled = false;
  }
});

$('otp-verify-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  setLoginStatus('');
  const code = $('otp-code').value.trim();
  if (!/^\d{6}$/.test(code)) {
    setLoginStatus('Enter the 6-digit numeric OTP code.');
    $('otp-code').focus();
    return;
  }
  const verifyBtn = $('otp-verify');
  verifyBtn.disabled = true;
  try {
    const displayName = $('display-name').value.trim();
    const res = await apiJson('/api/auth/verify-otp', {
      method: 'POST',
      body: JSON.stringify({
        phone: pendingPhone,
        region: pendingRegion,
        code,
        displayName: displayName || undefined,
      }),
    });
    clearInterval(resendTimer);
    if (!active) {
      backendReachable = true;
      enterAuthenticated(res.user);
    }
  } catch (err) {
    setLoginStatus(err.message || 'OTP verification failed.');
  } finally {
    verifyBtn.disabled = false;
  }
});

$('guest').addEventListener('click', () => enterGuest());

function enterGuest() {
  authUser = null;
  profileData = loadGuestProfile();
  enterApp('Guest', false);
}

function enterAuthenticated(user) {
  authUser = user;
  let draft;
  try { draft = JSON.parse(localStorage.getItem(draftKey(user.phone))); } catch {}
  const latest = Array.isArray(draft?.words) ? draft : user;
  profileData = {
    words: cleanKeys(latest.words),
    clip: typeof latest.clip === 'string' ? latest.clip : '',
  };
  const pending = latest !== user || user.pending;
  cacheSession(user, profileData, pending);
  if (pending) saveProfile();
  enterApp(user.displayName || user.maskedPhone, true);
}

/* ---------------- CURRENT LINE ---------------- */
const study = $('study');
const series = $('series');
const list = $('line-list');
const watchedFrames = new Map();
const player = new LinePlayer($('media'), showPlayback, seconds => {
  if (!active) return;
  const progress = Math.min(1, seconds / (active.end - active.start));
  $('progress').style.transform = 'scaleX(' + progress + ')';
});
let active;
let queue = [];
let suspended;
let hiddenLine;
let touch;

function icon(control, name, label) {
  control.querySelector('use').setAttribute('href', '#' + name);
  if (label) {
    control.setAttribute('aria-label', label);
    control.title = label;
  }
}

function showPlayback(state, message) {
  const playing = player.wanted;
  const failed = state === 'failed';
  const waiting = state === 'loading';
  if (state === 'playing' && active?.category === 'anime') previewCurrentLine();
  $('media').hidden = failed;
  $('unavailable').hidden = !failed;
  if (failed) {
    $('failure').textContent = message;
    $('offline-lines').hidden = !!active.asset;
  }
  study.dataset.state = state;
  icon($('play'), playing ? 'pause-icon' : 'triangle',
    playing ? 'Pause line' : state === 'ended' ? 'Play again' : 'Play line');
  $('playback-state').textContent = failed ? 'Unavailable' : waiting ? 'Loading' :
    state === 'paused' ? 'Paused' : state === 'blocked' ? 'Press play' :
    state === 'ended' ? 'Finished' : 'Playing';
}

// Use a frame the learner has already seen. The library never starts another
// player or fetches a video to make a preview. Frames live only in this tab.
function previewCurrentLine() {
  const line = active;
  const video = player.media.video;
  if (watchedFrames.has(line)) return;
  const render = () => {
    if (player.media?.video !== video || video.seeking || video.readyState < 2 ||
        video.currentTime < line.start || video.currentTime >= line.end) return;
    const frame = document.createElement('canvas');
    frame.width = 192;
    frame.height = 108;
    const ctx = frame.getContext('2d');
    if (!ctx) return;
    try {
      ctx.drawImage(video, 0, 0, frame.width, frame.height);
    } catch {
      return;
    }
    watchedFrames.set(line, frame);
    list.querySelector('[aria-current] .preview')?.replaceChildren(frame);
  };
  if (video.requestVideoFrameCallback) video.requestVideoFrameCallback(render);
  else requestAnimationFrame(render);
}

function enterApp(label, verified) {
  clearInterval(resendTimer);
  syncSaved();
  $('login').hidden = true;
  $('home').hidden = false;
  $('home').setAttribute('aria-label', 'Anilingo reels for ' + label);
  const profile = $('profile');
  profile.textContent = Array.from(label || 'G')[0].toUpperCase();
  profile.title = verified ? authUser.maskedPhone : 'Guest profile';
  $('account-switch').textContent = verified ? 'Sign out' : 'Back to sign in';
  const savedPlace = profileData.clip;
  // Before native playback, the same IDs pointed at external uploads.
  // Resume reading only if the learner explicitly entered text review.
  const reading = READING_LIBRARY.find(l => 'read:' + l.id === savedPlace);
  const retired = READING_LIBRARY.find(l => l.id === savedPlace);
  const resume = LESSONS.find(l => l.id === savedPlace) ||
    (retired && LESSONS.find(l => l.collection === retired.collection));
  const offline = !navigator.onLine || location.protocol === 'file:';
  let preferred;
  try { preferred = sessionStorage.getItem(SERIES_KEY); } catch {}
  const lastFilterFits = resume && Array.from(series.options).some(o => o.value === preferred) &&
    matches(resume, preferred);
  if (reading) filter('read:' + reading.collection, reading);
  else if (offline) filter('offline', resume);
  else if (lastFilterFits) filter(preferred, resume);
  else filter(resume?.asset ? 'offline' : 'anime', resume);
  window.scrollTo(0, 0);
}

for (const name of new Set(LESSONS.filter(l => l.category === 'anime').map(l => l.collection))) {
  $('shows').append(new Option(name, name));
}
for (const name of new Set(READING_LIBRARY.map(l => l.collection))) {
  $('readings').append(new Option(name + ' · Text', 'read:' + name));
}

function matches(line, value) {
  if (!line.category) return value === 'read:' + line.collection;
  return value === 'all' || line.category === value ||
    (value === 'offline' && !!line.asset) || line.collection === value;
}

function filter(value, resume) {
  series.value = value;
  if (!series.selectedOptions.length) {
    series.value = navigator.onLine ? 'anime' : 'offline';
  }
  const activeFilter = series.value;
  $('selection').textContent = series.selectedOptions[0]?.text || '';
  try { sessionStorage.setItem(SERIES_KEY, activeFilter); } catch {}
  const available = activeFilter.startsWith('read:') ? READING_LIBRARY : LESSONS;
  queue = available.filter(line => matches(line, activeFilter));
  $('total').textContent = queue.length + (queue.length === 1 ? ' line' : ' lines');
  list.replaceChildren(...queue.map(libraryRow));
  list.scrollTop = 0;
  select(queue.includes(resume) ? resume : queue[0]);
}

function libraryRow(line, index) {
  const item = make('li');
  const row = button('library-line', '', () => {
    if ($('library-dialog').open) dismiss($('library-dialog'), false);
    select(line);
    if (study.getBoundingClientRect().top < 0) study.scrollIntoView();
  });
  const thumbnail = make('span', 'preview', String(index + 1).padStart(2, '0'));
  thumbnail.setAttribute('aria-hidden', 'true');
  if (watchedFrames.has(line)) {
    thumbnail.append(watchedFrames.get(line));
  } else if (line.asset || (navigator.onLine && line.thumbnail)) {
    const image = new Image();
    image.alt = '';
    image.loading = 'lazy';
    image.referrerPolicy = 'no-referrer';
    image.addEventListener('error', () => image.remove());
    image.addEventListener('load', () => image.classList.add('loaded'));
    image.src = line.asset ? 'assets/' + line.asset + '.webp' : line.thumbnail;
    thumbnail.append(image);
  }
  const info = make('span', 'line-info');
  const preview = make('span', '', line.words.map(t => typeof t === 'string' ? t : t[0]).join(''));
  preview.lang = 'ja';
  const prefix = series.value === line.collection ? '' : line.collection + ' · ';
  info.append(make('strong', '', prefix + line.title), preview);
  const duration = make('span', 'seconds', durationText(line));
  row.append(thumbnail, info, duration);
  item.append(row);
  return item;
}

const durationText = line => line.category ? (line.end - line.start).toFixed(1) + 's' : '';

function highlightRow() {
  const row = list.children[queue.indexOf(active)];
  list.querySelector('[aria-current]')?.removeAttribute('aria-current');
  if (!row) return;
  row.firstChild.setAttribute('aria-current', 'true');
  if (!list.clientHeight) return;
  if (row.offsetTop < list.scrollTop) list.scrollTop = row.offsetTop;
  else if (row.offsetTop + row.offsetHeight > list.scrollTop + list.clientHeight) {
    list.scrollTop = row.offsetTop + row.offsetHeight - list.clientHeight;
  }
}

function select(line) {
  active = line;
  const position = queue.indexOf(line) + 1;
  $('counter').textContent = position + ' / ' + queue.length;
  $('duration').textContent = durationText(line);
  $('collection').textContent = line.collection;
  $('scene').textContent = line.title;
  $('romaji').textContent = line.romaji;
  $('translation').textContent = line.english;
  $('source').href = line.sourceUrl || 'credits.html';
  $('source').querySelector('span').textContent = line.sourceLabel || '';
  $('reading-mode').hidden = !!line.category;
  $('audio-label').textContent = !line.original ? 'Practice dub' :
    line.asset ? 'Original Japanese · Offline' : 'Original Japanese';
  const tokens = [];
  for (const token of line.words) {
    if (typeof token === 'string') {
      // Keep closing punctuation on the same line as its word on small phones.
      if (tokens.length && !token.startsWith('「')) {
        const group = make('span', 'word-end');
        group.append(tokens.pop(), token);
        tokens.push(group);
      } else tokens.push(token);
      continue;
    }
    const key = wordKey(line, token);
    const word = button('token', token[0], () => explain(key));
    word.setAttribute('aria-label', token[0] + ' — tap for meaning');
    word.dataset.key = key;
    word.classList.toggle('known', profileData.words.includes(key));
    tokens.push(word);
  }
  $('tokens').replaceChildren(...tokens);
  highlightRow();
  if (line.category) player.select(line);
  else {
    player.stop();
    study.dataset.state = 'reading';
  }
  const place = line.category ? line.id : 'read:' + line.id;
  if (profileData.clip !== place) {
    profileData.clip = place;
    saveProfile();
  }
}

function step(direction) {
  const next = (queue.indexOf(active) + direction + queue.length) % queue.length;
  select(queue[next]);
  if (study.getBoundingClientRect().top < 0) study.scrollIntoView();
}

function togglePlay() {
  if (!active?.category) return;
  if (player.wanted) player.pause();
  else player.play();
}

function setSound(muted) {
  player.setMuted(muted);
  icon($('sound'), muted ? 'muted' : 'volume', muted ? 'Enable sound' : 'Mute sound');
}

function setSpeed(rate) {
  player.setRate(rate);
  const slow = rate !== 1;
  const control = $('speed');
  control.textContent = rate + '×';
  control.setAttribute('aria-pressed', String(slow));
  control.title = slow ? 'Return to normal speed' : 'Slow playback';
}

series.addEventListener('change', () => filter(series.value));
$('find-scene').onclick = () => filter(active.collection);
$('offline-lines').onclick = () => filter('offline');
$('prev').onclick = () => step(-1);
$('next').onclick = () => step(1);
$('retry').onclick = () => player.select(active);
$('play').onclick = togglePlay;
$('media').onclick = togglePlay;
$('replay').onclick = () => player.replay();
$('sound').onclick = () => setSound(!player.muted);
$('speed').onclick = () => setSpeed(player.rate === 1 ? .75 : 1);

for (const aid of document.querySelectorAll('.aid')) {
  const target = $(aid.getAttribute('aria-controls'));
  const key = 'anilingo.show.' + target.id;
  function setShown(shown) {
    aid.setAttribute('aria-pressed', String(shown));
    target.hidden = !shown;
    icon(aid, shown ? 'eye' : 'eye-off');
  }
  try { setShown(localStorage.getItem(key) !== 'false'); } catch {}
  aid.onclick = () => {
    setShown(target.hidden);
    try { localStorage.setItem(key, String(!target.hidden)); } catch {}
  };
}

/* ---------------- WORDS & SHEETS ---------------- */
function present(sheet) {
  suspended = player.wanted ? active : null;
  player.pause();
  sheet.showModal();
  sheet.scrollTop = 0;
}

function dismiss(sheet, resume = true) {
  if (resume && sheet === $('account') && $('account-switch').disabled) return;
  sheet.close();
  if (sheet === $('library-dialog')) {
    $('sidebar').append($('library'));
    highlightRow();
  }
  if (resume && suspended === active && !document.hidden) player.play();
  suspended = null;
}

for (const sheet of document.querySelectorAll('dialog')) {
  sheet.querySelector('.close').onclick = () => dismiss(sheet);
  sheet.oncancel = event => {
    event.preventDefault();
    dismiss(sheet);
  };
  sheet.onclick = event => {
    if (event.target !== sheet) return;
    const box = sheet.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) dismiss(sheet);
  };
}

$('browse').onclick = () => {
  const sheet = $('library-dialog');
  sheet.append($('library'));
  present(sheet);
  highlightRow();
};

function explain(key) {
  currentWord = key;
  const [term, reading, meaning, note] = glossary.get(key).t;
  $('term').textContent = term;
  $('reading').textContent = reading;
  $('meaning').textContent = meaning;
  $('note').textContent = note;
  syncWordButton();
  present($('word'));
}

function syncWordButton() {
  const saved = profileData.words.includes(currentWord);
  $('word-save').textContent = saved ? 'Remove from saved' : 'Save word';
  $('word-save').setAttribute('aria-pressed', String(saved));
}

function toggleWord(key) {
  const saved = profileData.words.includes(key);
  if (saved) profileData.words = profileData.words.filter(k => k !== key);
  else profileData.words.unshift(key);
  for (const word of $('tokens').querySelectorAll('.token')) {
    if (word.dataset.key === key) word.classList.toggle('known', !saved);
  }
  saveProfile();
  syncSaved();
}

$('word-save').onclick = () => {
  toggleWord(currentWord);
  syncWordButton();
};

function renderSaved() {
  $('saved-empty').hidden = profileData.words.length > 0;
  $('saved-list').replaceChildren(...profileData.words.map(key => {
    const entry = glossary.get(key);
    const ref = parseBookmark(key);
    if (!entry && !ref) return null;
    const t = entry?.t || [ref.collection, '', 'Saved sentence from an earlier version.'];
    const item = make('li');
    const info = make('div');
    const term = make('strong', '', t[0]);
    if (entry) term.lang = 'ja';
    info.append(term, make('span', '', t[1]), make('p', '', t[2]));
    item.append(info);
    const line = entry?.lesson;
    if (line) {
      const action = line.category ? 'Play line' : 'Read line';
      const open = button('open-line', action, () => {
        dismiss($('saved'), false);
        if (queue.includes(line)) select(line);
        else filter(!line.category ? 'read:' + line.collection : line.asset ? 'offline' : line.collection, line);
        study.focus({ preventScroll: true });
        if (study.getBoundingClientRect().top < 0) study.scrollIntoView();
      });
      open.setAttribute('aria-label', action + ' · ' + line.collection + ' · ' + line.title);
      item.append(open);
    } else if (ref) {
      const link = make('a', 'open-line', 'Original ↗');
      link.href = 'https://nadeshiko.co/en/sentence/' + ref.id;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      item.append(link);
    } else {
      info.append(make('small', '', 'Text review · ' + t[3]));
    }
    const remove = button('circle remove', '×', () => {
      toggleWord(key);
      renderSaved();
    });
    remove.setAttribute('aria-label', 'Remove ' + t[0] + ' from saved');
    item.append(remove);
    return item;
  }).filter(Boolean));
}

$('saved-open').onclick = () => {
  renderSaved();
  present($('saved'));
};

$('profile').onclick = () => {
  $('account-meta').textContent = authUser
    ? 'Signed in as ' + (authUser.displayName || authUser.maskedPhone) +
      (pendingSave ? '. Changes are saved on this device until you reconnect.' : '.')
    : 'You’re listening as a guest. Your saved words stay on this device.';
  present($('account'));
};

$('account-switch').onclick = async () => {
  if (!authUser) return leaveStudy();
  if (changedAccount()) return;
  const info = $('account-meta');
  if (!navigator.onLine) {
    info.textContent = 'Reconnect to sync your words and sign out. Your changes are saved on this device.';
    return;
  }
  const owner = authUser;
  const close = $('account').querySelector('.close');
  close.disabled = $('account-switch').disabled = true;
  info.textContent = 'Saving your place and signing out…';
  try {
    backendReachable = true;
    await flushSave();
    if (authUser !== owner || changedAccount()) return;
    if (pendingSave) {
      info.textContent = 'Your changes are still on this device. Reconnect and try signing out again.';
      return;
    }
    await apiJson('/api/auth/logout', {
      method: 'POST', body: JSON.stringify({ expectedPhone: owner.phone }), signal: AbortSignal.timeout?.(10000),
    });
    if (authUser !== owner || changedAccount()) return;
    clearCachedSession();
    leaveStudy();
  } catch (error) {
    if (authUser !== owner) return;
    if (error.status === 409) return leaveStudy('Your account changed. Reload to continue.');
    info.textContent = 'You’re still signed in. Check your connection and try again.';
  } finally {
    close.disabled = $('account-switch').disabled = false;
  }
};

// Cookies and local storage are shared between tabs. Never let a stale tab
// continue studying under the new learner's identity or clear their cache.
window.addEventListener('storage', event => {
  if (!authUser || (event.key !== SESSION_CACHE_KEY && event.key !== null)) return;
  if (loadCachedSession()?.phone !== authUser.phone) {
    leaveStudy('Your account changed in another tab. Reload to continue.');
  }
});

function leaveStudy(message = '') {
  const sheet = document.querySelector('dialog[open]');
  if (sheet) dismiss(sheet, false);
  player.stop();
  player.line = null;
  $('source').removeAttribute('href');
  watchedFrames.clear();
  queue = [];
  list.replaceChildren();
  $('saved-list').replaceChildren();
  $('tokens').replaceChildren();
  for (const id of ['scene','romaji','translation','term','reading','meaning','note']) $(id).textContent = '';
  authUser = null;
  profileData = { words: [], clip: '' };
  active = null;
  pendingSave = null;
  hiddenLine = null;
  setSound(false);
  setSpeed(1);
  $('home').hidden = true;
  $('otp-request-form').reset();
  $('otp-verify-form').reset();
  $('otp-verify-form').hidden = true;
  $('otp-request-form').hidden = false;
  $('sandbox-sms').hidden = true;
  setLoginStatus(message);
  $('login').hidden = false;
  window.scrollTo(0, 0);
}

/* ---------------- NAVIGATION & STARTUP ---------------- */
document.addEventListener('keydown', event => {
  if (!active || document.querySelector('dialog[open]') || event.altKey || event.ctrlKey ||
      event.metaKey || event.target.matches('select, input, textarea')) return;
  if (event.key === 'ArrowUp' || event.key === 'PageUp') step(-1);
  else if (event.key === 'ArrowDown' || event.key === 'PageDown') step(1);
  else if (event.key.toLowerCase() === 'r' && active.category) player.replay();
  else if (event.key === ' ' && !event.target.matches('button, a')) togglePlay();
  else return;
  event.preventDefault();
});

// Short phones must still be able to scroll to the last words of long lines.
study.addEventListener('touchstart', event => {
  touch = event.touches.length === 1 && !event.target.closest('select, a')
    ? { x: event.touches[0].clientX, y: event.touches[0].clientY, scroll: window.scrollY,
        picture: !!event.target.closest('#media'), line: active } : null;
}, { passive: true });
$('media').addEventListener('touchmove', event => {
  // Claim vertical swipes before touchend. Otherwise the browser can treat
  // the next tap on a control as stopping a scroll and swallow the click.
  if (!touch?.picture || event.touches.length !== 1 || !event.cancelable) return;
  const point = event.touches[0];
  const dy = Math.abs(point.clientY - touch.y);
  if (dy > 8 && dy > Math.abs(point.clientX - touch.x)) event.preventDefault();
}, { passive: false });
study.addEventListener('touchcancel', () => { touch = null; });
study.addEventListener('touchend', event => {
  const origin = touch;
  touch = null;
  if (!origin || event.touches.length || !active || origin.line !== active) return;
  const dx = event.changedTouches[0].clientX - origin.x;
  const dy = event.changedTouches[0].clientY - origin.y;
  if (Math.abs(window.scrollY - origin.scroll) >= 16) return;
  if (Math.abs(dy) > 58 && Math.abs(dy) > Math.abs(dx) * 1.5) {
    if (event.cancelable) event.preventDefault();
    step(dy < 0 ? 1 : -1);
  } else if (origin.picture && Math.hypot(dx, dy) <= 12 && event.cancelable) {
    // A tap just after a swipe may not synthesize a click. Handle it once
    // here and suppress the compatibility click when the browser sends one.
    event.preventDefault();
    togglePlay();
  }
}, { passive: false });

document.addEventListener('visibilitychange', () => {
  if (!active) return;
  if (document.hidden) {
    hiddenLine = player.wanted ? active : null;
    player.pause();
  } else {
    if (hiddenLine === active && !document.querySelector('dialog[open]')) player.play();
    hiddenLine = null;
  }
});

window.addEventListener('offline', () => {
  if (active?.category === 'anime' && player.state !== 'ended' && !player.isLineBuffered()) {
    player.fail('You’re offline. This line needs a connection.');
  }
});
window.addEventListener('online', () => {
  backendReachable = true;
  flushSave();
});

async function boot() {
  if ('serviceWorker' in navigator && window.isSecureContext &&
      location.protocol !== 'file:' && !navigator.userAgent.includes('Anilingo/')) {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
  if (!backendReachable) {
    $('login-hint').textContent = 'Offline mode. Continue as guest to study the local clips.';
    return;
  }
  const cached = loadCachedSession();
  try {
    const me = await apiJson('/api/auth/me');
    if (active) return;
    if (me.authenticated && me.user) {
      const unsynced = cached?.phone === me.user.phone && cached.pending;
      enterAuthenticated(unsynced ? cached : me.user);
    } else clearCachedSession();
  } catch {
    if (active) return;
    backendReachable = false;
    if (cached) enterAuthenticated(cached);
    else $('login-hint').textContent = 'Phone sign-in is unavailable. You can continue as a guest.';
  }
}

boot();

