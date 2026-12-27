'use strict';

// Run the same plain script that the web page and Android WebView load.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.join(__dirname, '..');
const context = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(root, 'lessons.js'), 'utf8'), context);
const lines = vm.runInContext('LESSONS', context);
const anime = lines.filter(line => line.category === 'anime');
const shows = ['Naruto', 'Solo Leveling', 'Demon Slayer', 'Jujutsu Kaisen', 'Death Note', 'Dan Da Dan'];
const ids = new Set();
const windows = new Map();
const archive = vm.runInContext('READING_LIBRARY', context);
assert.equal(archive.length, 72);
assert.equal(new Set([...lines,...archive].map(l => l.id)).size, lines.length + archive.length);
for (const show of shows) assert.ok(archive.some(l => l.collection === show));
for (const line of archive) {
  assert.ok(!line.videoId && !line.playlist && !line.videoUrl && !line.asset && !line.start && !line.end);
  assert.ok(line.words.some(Array.isArray) && line.romaji && line.english);
}
for (const line of lines) {
  const { id, start, end, words, playlist, videoUrl, asset } = line;
  assert.ok(!line.cues, id + ' must represent one spoken line');
  assert.match(id, /^[a-z][a-z0-9-]+$/);
  assert.ok(!ids.has(id), 'duplicate line ' + id);
  ids.add(id);
  assert.ok(Number.isFinite(start) && start >= 0 && Number.isFinite(end) &&
    end - start >= 0.65 && end - start <= 8, id + ' must have a short, explicit window');
  const media = playlist || videoUrl || asset;
  if (line.category === 'anime') {
    assert.ok(!line.videoId && !asset && !!playlist !== !!videoUrl, id);
    assert.match(media, /^https:\/\/[^?#@\s]+\.(?:m3u8|mp4)$/, id + ' needs a stable, public media URL');
    if (playlist) {
      assert.match(playlist, /^https:\/\/video\.bsky\.app\/watch\/did%3Aplc%3A[a-z0-9]+\/baf[a-z0-9]+\/playlist\.m3u8$/);
      assert.equal(line.thumbnail, playlist.replace('playlist.m3u8','thumbnail.jpg'));
      assert.match(line.sourceUrl, /^https:\/\/bsky\.app\/profile\/[\w.-]+\/post\/[a-z0-9]+$/);
    } else {
      assert.ok(Number.isFinite(line.sourceDuration) && line.sourceDuration >= end,
        id + ' must fit its exact MP4');
      assert.match(line.thumbnail, /^https:\/\//);
    }
    assert.match(line.sourceUrl, /^https:\/\//);
    assert.notEqual(line.sourceUrl, media);
    assert.ok(line.original && line.sourceLabel && shows.includes(line.collection), id);
  } else {
    assert.ok(!playlist && !videoUrl && asset && fs.existsSync(path.join(root, 'assets', asset + '.mp4')), id);
    assert.equal(line.original, line.category === 'open');
  }
  const history = windows.get(media) || [];
  for (const other of history) {
    assert.ok(end <= other.start || start >= other.end, id + ' overlaps ' + other.id);
  }
  windows.set(media, [...history, line]);
  assert.ok(line.title && line.collection && line.english && line.romaji && words.some(Array.isArray), id);
  assert.doesNotMatch(line.romaji, /[()]/, id + ' should not read stage directions');
  for (const word of words) {
    if (typeof word === 'string') {
      assert.match(word, /^[、。…？！「」]+$/, id + ' leaves text untappable');
      continue;
    }
    assert.equal(word.length, 4);
    assert.ok(word.every(value => typeof value === 'string' && value.trim()), id);
  }
}
for (const show of shows) {
  const matches = anime.filter(line => line.collection === show);
  assert.ok(new Set(matches.map(line => line.romaji)).size >= 4, 'missing distinct lines for ' + show);
}
assert.equal(new Set(anime.map(l=>l.collection)).size, shows.length);
assert.equal(anime.length, 54);
assert.equal(new Set(anime.map(l=>l.playlist || l.videoUrl)).size, vm.runInContext('Object.keys(PUBLISHERS).length', context));
assert.equal(anime[0].words.map(w=>w[0]).join(''),'お前、本気か？');
const apps = ['index.html','app.js','lessons.js','player.js','credits.js'].map(f=>fs.readFileSync(path.join(root,f),'utf8')).join(' ');
assert.doesNotMatch(apps, /iframe|youtube|ytimg|loadVideoById|cueVideoById|reader-key|api\.nadeshiko|read_media|SceneLibrary|connectSeries/i);
const sw = vm.createContext({ self: { addEventListener() {} } });
vm.runInContext(fs.readFileSync(path.join(root, 'sw.js'), 'utf8') + '\nglobalThis.__swFiles = FILES;', sw);
for (const entry of sw.__swFiles) {
  if (entry === './') continue;
  assert.ok(fs.existsSync(path.join(root, entry)), 'sw.js missing cached file ' + entry);
}
assert.deepEqual(
  Array.from(vm.runInContext('LOCAL_REELS', sw)).sort(),
  [...new Set(lines.filter(line => line.asset).map(line => line.asset))].sort(),
  'service worker local reels must match the lesson catalogue'
);

// Exercise cached byte-range responses without loading the full media buffer.
let fetchHandler;
const bytes = new Blob(['abcdefgh']);
const cached = {
  headers: new Headers({ 'Content-Type': 'video/mp4' }),
  async blob() { return bytes; },
};
const rangeWorker = vm.createContext({
  self: {
    location: { origin: 'https://example.test' },
    addEventListener(type, handler) {
      if (type === 'fetch') fetchHandler = handler;
    },
    skipWaiting() {},
    clients: { claim() {} },
  },
  caches: { async open() { return { async match() { return cached; } }; } },
  fetch: async () => { throw new Error('cache fixture should satisfy the request'); },
  URL,
  Response,
  Headers,
});
vm.runInContext(fs.readFileSync(path.join(root, 'sw.js'), 'utf8'), rangeWorker);
async function requestRange(value) {
  let responsePromise;
  const headers = new Headers(value ? { Range: value } : {});
  fetchHandler({
    request: { method: 'GET', url: 'https://example.test/assets/clip.mp4', headers },
    respondWith(response) { responsePromise = response; },
  });
  return responsePromise;
}
void (async () => {
  const partial = await requestRange('bytes=2-5');
  assert.equal(partial.status, 206);
  assert.equal(await partial.text(), 'cdef');
  assert.equal(partial.headers.get('Content-Range'), 'bytes 2-5/8');
  assert.equal(partial.headers.get('Content-Length'), '4');
  const suffix = await requestRange('bytes=-2');
  assert.equal(await suffix.text(), 'gh');
  const unsatisfiable = await requestRange('bytes=8-9');
  assert.equal(unsatisfiable.status, 416);
  assert.equal(unsatisfiable.headers.get('Content-Range'), 'bytes */8');
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
assert.equal(new Set(lines.filter(line => line.asset).map(line => line.asset)).size, 9);
const lookup = vm.runInContext('buildGlossary()', context);
// Independent snapshot of the pre-reels catalogue. The old keys counted
// punctuation positions, even though punctuation was never saved.
for (const line of archive) {
  for (const t of line.words.filter(Array.isArray)) {
    const entry = lookup.get(line.id + ':' + t[0]);
    assert.equal(entry.i, -1);
    assert.equal(entry.lesson, line);
  }
}
let migrated = 0;
for (const [prefix, terms] of Object.entries(require('./legacy_words.json'))) {
  terms.forEach((term, index) => {
    if (!term) return;
    const key = prefix + ':' + index;
    const entry = lookup.get(key);
    assert.equal(entry?.t[0], term, 'old word ' + key);
    assert.equal(lookup.get(entry.key)?.t[0], term, 'resaved word ' + key);
    migrated++;
  });
}
assert.equal(migrated, 240);
assert.equal(lookup.get('solo-leveling-arise:0:2').i, -1, 'do not play a stage direction');
for (const { i, t } of lookup.values()) {
  if (i !== -1) assert.ok(lines[i].words.some(w => Array.isArray(w) && w[0] === t[0]), t[0]);
}
console.log('PASS', anime.length, 'direct reels, 72 text lines across six series,', lines.length - anime.length,
  'local lines, disjoint audio windows and saved-word compatibility');
