'use strict';

// Exercise the native player in isolation, including events a slow source can
// deliver after a swipe. Real decoding and touch gestures are covered in Chrome.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
class Video extends EventTarget {
  constructor() {
    super();
    this.currentTime = 0;
    this.duration = 120;
    this.paused = true;
    this.seeking = false;
    this.readyState = 4;
    this.controls = false;
    this.style = {};
    this.loads = 0;
    this.buffered = { length: 1, start: () => 10, end: () => 18 };
  }
  emit(type) { this.dispatchEvent(new Event(type)); }
  setAttribute(name, value) { this[name] = value; }
  removeAttribute(name) { delete this[name]; }
  canPlayType() { return ''; }
  play() {
    assert.ok(this.currentTime >= 12 && this.currentTime < 14, 'no preroll or adjacent dialogue');
    this.paused = false;
    this.emit('playing');
    return Promise.resolve();
  }
  pause() { this.paused = true; }
  load() { this.loads++; }
}
class Hls {
  static isSupported() { return true; }
  static Events = { ERROR: 'error', FRAG_BUFFERED: 'buffer', MANIFEST_PARSED: 'manifest' };
  constructor(options) { this.options = options; this.handlers = {}; Hls.latest = this; }
  attachMedia(video) { this.video = video; }
  loadSource(url) { this.url = url; }
  startLoad(time) { this.start = time; }
  stopLoad() { this.stopped = true; }
  destroy() { this.dead = true; }
  on(name, fn) { this.handlers[name] = fn; }
}
let tick;
const host = { replaceChildren(node) { this.child = node; } };
const context = vm.createContext({
  window: { Hls }, Hls, document: {
    hidden: false, createElement(tag) { assert.equal(tag, 'video'); return new Video(); },
  },
  navigator: { onLine: true }, performance, setTimeout, clearTimeout,
  requestAnimationFrame: fn => { tick = fn; }, cancelAnimationFrame: () => { tick = undefined; },
});
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'player.js'), 'utf8'), context);
const Player = vm.runInContext('LinePlayer', context);
let progress;
const player = new Player(host, () => {}, time => { progress = time; });
const line = { start: 12, end: 14, title: 'Dialogue', playlist: 'https://video.bsky.app/example/playlist.m3u8' };
function ready(v) {
  v.emit('loadedmetadata');
  v.emit('seeked');
  v.emit('canplay');
}
try {
  player.select(line);
  const video = host.child;
  const stream = Hls.latest;
  assert.equal(stream?.url, line.playlist);
  assert.ok(video.playsInline && !video.controls && !video.loop);
  assert.ok(video.paused, 'never start the full recording while a seek is pending');
  video.currentTime = 21;
  video.emit('timeupdate');
  assert.equal(player.state, 'loading', 'ignore the source clock before the initial seek');
  ready(video);
  assert.equal(player.state, 'playing');
  assert.equal(video.muted, false);
  assert.equal(video.currentTime, 12);
  assert.ok(player.isLineBuffered());
  player.setRate(.75);
  player.setMuted(true);
  video.currentTime = 13;
  tick();
  assert.equal(progress, 1);
  video.currentTime = 14;
  tick();
  assert.equal(player.state, 'ended');
  assert.ok(video.paused && !player.wanted);
  assert.equal(tick, undefined);
  assert.equal(progress, 2);
  // Queued media events and opening a study sheet must not start another pass.
  for (const event of ['timeupdate', 'pause', 'ended', 'seeked', 'canplay', 'playing', 'waiting']) {
    video.emit(event);
  }
  stream.handlers.buffer();
  player.pause();
  context.document.hidden = true;
  player.play();
  player.replay();
  context.document.hidden = false;
  player.setRate(1);
  player.setMuted(false);
  assert.equal(player.state, 'ended');
  assert.equal(video.currentTime, 14);
  assert.ok(video.paused && !player.wanted);
  assert.equal(progress, 2);
  player.setRate(.75);
  player.setMuted(true);
  player.play();
  assert.equal(video.currentTime, 12);
  assert.equal(host.child, video);
  assert.equal(video.loads, 0);
  assert.equal(video.playbackRate, .75);
  assert.ok(video.muted && !video.paused);
  assert.equal(player.state, 'playing');
  assert.equal(progress, 0);
  player.pause();
  video.emit('ended');
  video.emit('playing');
  assert.ok(video.paused && !player.wanted);
  player.select({ ...line, asset: 'kosys-greeting', playlist: null });
  assert.ok(stream.dead);
  const second = host.child;
  ready(second);
  assert.ok(second.src.endsWith('.mp4#t=12,14'));
  assert.ok(video.paused && second.muted && second.playbackRate === .75);
  video.emit('error');
  stream.handlers.error('error', {fatal: true});
  assert.equal(player.state, 'playing');
  assert.equal(host.child, second);
  player.setMuted(false);
  player.pause();
  second.currentTime = 13;
  player.play();
  assert.equal(second.currentTime, 13);
  player.replay();
  assert.equal(second.currentTime, 12);
  player.select(line, false);
  host.child.buffered = {length:1, start:()=>10, end:()=>13};
  ready(host.child);
  assert.ok(host.child.paused && !player.wanted);
  assert.ok(!player.isLineBuffered());
  player.play();
  assert.ok(host.child.paused, 'hold audio until the complete utterance is buffered');
  host.child.buffered = {length:1, start:()=>10, end:()=>15};
  Hls.latest.handlers.buffer();
  assert.ok(!host.child.paused && Hls.latest.stopped);
  player.select({ ...line, end: 38 });
  assert.equal(player.state, 'failed', 'do not play an unbounded or oversized source');
  player.select(line);
  host.child.duration = 12.5;
  host.child.emit('loadedmetadata');
  assert.equal(player.state, 'failed');
  const direct = { ...line, playlist: null, videoUrl: 'https://example.org/scene.mp4', sourceDuration: 120 };
  player.select(direct);
  const file = host.child;
  assert.equal(file.src, direct.videoUrl + '#t=12,14');
  assert.equal(file.crossOrigin, 'anonymous');
  assert.ok(file.paused && !file.controls && !file.loop);
  ready(file);
  assert.equal(file.currentTime, 12);
  for (const event of ['timeupdate', 'pause', 'ended', 'canplay']) {
    // Native #t playback may pause just shy of the nominal end timestamp.
    const end = event === 'pause' ? 13.96 : 14;
    file.currentTime = end;
    if (event === 'pause' || event === 'ended') file.pause();
    file.ended = event === 'ended';
    file.emit(event);
    assert.equal(file.currentTime, end);
    assert.equal(player.state, 'ended', event);
    assert.ok(file.paused && !player.wanted);
    assert.equal(progress, 2);
    file.ended = false;
    if (event === 'pause') player.play();
    else player.replay();
    assert.equal(file.currentTime, 12, 'only a deliberate replay restarts the video');
    assert.equal(file.loads, 0);
    assert.equal(host.child, file);
    assert.equal(player.state, 'playing');
  }
  player.select(direct);
  const replaced = host.child;
  replaced.duration = 125;
  ready(replaced);
  assert.equal(player.state, 'failed', 'reject a changed recording even when it still contains the interval');
  assert.ok(replaced.paused);
  assert.equal(player.media, null);
} finally {
  player.stop();
}
console.log('PASS native playback, one-shot endings, manual replay, late events, rate and mute');
