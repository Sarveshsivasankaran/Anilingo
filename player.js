'use strict';

// A reel owns exactly one native video. Its clock, rate and audio all belong
// to the same element. Only a learner's action can replay a finished line.
class LinePlayer {
  constructor(host, onState, onProgress) {
    this.host = host;
    this.onState = onState;
    this.onProgress = onProgress;
    this.state = 'idle';
    this.muted = false;
    this.rate = 1;
    this.wanted = false;
  }

  status(state, message = '') {
    clearTimeout(this.timeout);
    if (state === 'loading') {
      this.timeout = setTimeout(() => this.fail('The scene took too long to load.'), 20000);
    }
    this.state = state;
    this.onState(state, message);
  }

  clearClock() {
    cancelAnimationFrame(this.tick);
    clearTimeout(this.boundary);
  }

  stop() {
    this.wanted = false;
    this.clearClock();
    clearTimeout(this.timeout);
    // Forget the outgoing selection first. Pending events and play() promises
    // from that source must never take ownership of the next reel.
    const old = this.media;
    this.media = null;
    if (old) {
      old.video.pause();
      old.stream?.destroy();
      old.video.removeAttribute('src');
      old.video.load();
    }
    this.host.replaceChildren();
    this.state = 'idle';
  }

  fail(message) {
    this.stop();
    this.status('failed', message);
  }

  select(line, play = true) {
    this.stop();
    this.line = line;
    this.onProgress(0);
    const { start, end, asset, playlist, videoUrl } = line;
    const validAsset = typeof asset === 'string' && /^[a-z0-9-]+$/.test(asset);
    const validPlaylist = typeof playlist === 'string' && playlist.startsWith('https://');
    const validVideoUrl = typeof videoUrl === 'string' && videoUrl.startsWith('https://');
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 ||
        end - start < .5 || end - start > 8 || !(validAsset || validPlaylist || validVideoUrl)) {
      return this.fail('This line doesn’t have a playable scene.');
    }
    if (!asset && !navigator.onLine) return this.fail('You’re offline. This line needs a connection.');
    this.wanted = play && !document.hidden;
    this.status(this.wanted ? 'loading' : 'paused');

    const video = document.createElement('video');
    const media = this.media = { video, ready: false, inRange: false, starting: false };
    video.playsInline = true;
    video.controls = false;
    video.loop = false;
    video.disablePictureInPicture = true;
    video.disableRemotePlayback = true;
    if (videoUrl) video.crossOrigin = 'anonymous';
    video.preload = 'auto';
    video.muted = this.muted;
    video.setAttribute('aria-label', line.title);
    // A browser can paint frame zero while seeking. Reveal the first frame
    // of this line once, then keep it visible through every subsequent seek.
    video.style.visibility = 'hidden';
    const listen = (type, action) => video.addEventListener(type, () => {
      if (this.media === media) action();
    });
    listen('loadedmetadata', () => {
      if (line.sourceDuration && Math.abs(video.duration - line.sourceDuration) > .25) {
        return this.fail('This video has changed and may no longer match the line.');
      }
      if (!Number.isFinite(video.duration) || line.end > video.duration + .10) {
        return this.fail('The selected scene is incomplete.');
      }
      media.ready = true;
      video.playbackRate = this.rate;
      video.currentTime = start;
      this.ready(media);
    });
    listen('seeked', () => this.ready(media));
    listen('canplay', () => this.ready(media));
    listen('playing', () => {
      if (!this.wanted || document.hidden || !media.inRange) return video.pause();
      if (this.state !== 'playing') this.status('playing');
      this.watch(media);
    });
    listen('timeupdate', () => {
      if (!video.seeking && video.currentTime >= line.end) this.finish(media);
    });
    listen('pause', () => {
      if (!this.wanted || !video.paused || video.seeking || !media.inRange) return;
      // Some native players pause automatically at a #t fragment boundary.
      if (video.ended || video.currentTime >= line.end - .06) this.finish(media);
      else this.pause();
    });
    listen('ended', () => {
      if (video.ended) this.finish(media);
    });
    listen('waiting', () => {
      if (this.wanted && this.state === 'playing' && !video.seeking) {
        this.clearClock();
        this.status('loading');
      }
    });
    listen('error', () => this.fail(asset ? 'Couldn’t open the local clip.' : 'This scene is unavailable right now.'));
    this.host.replaceChildren(video);

    if (playlist && window.Hls?.isSupported()) {
      const stream = media.stream = new Hls({
        startPosition: start,
        // Keep the selected fragments in memory for replay. Fetch only far
        // enough to include the whole line, even across a segment boundary.
        maxBufferLength: end - start + .2, maxMaxBufferLength: end - start + .2,
        backBufferLength: 16,
        capLevelToPlayerSize: true, enableWorker: false,
      });
      stream.on(Hls.Events.ERROR, (_, error) => {
        if (this.media === media && error.fatal) this.fail('Couldn’t stream this scene. Try again or choose another line.');
      });
      stream.on(Hls.Events.FRAG_BUFFERED, () => {
        if (this.media === media) this.ready(media);
      });
      stream.loadSource(playlist);
      stream.attachMedia(video);
    } else if (playlist && !video.canPlayType('application/vnd.apple.mpegurl')) {
      this.fail('This browser can’t play the stream. Try an offline line.');
    } else {
      const url = asset ? 'assets/' + asset + '.mp4' : playlist || videoUrl;
      video.src = url + '#t=' + start + ',' + end;
    }
  }

  isLineBuffered() {
    const video = this.media?.video;
    if (!video || !this.media.ready) return false;
    let through = this.line.start;
    for (let i = 0; i < video.buffered.length; i++) {
      if (video.buffered.start(i) > through + .15) break;
      through = Math.max(through, video.buffered.end(i));
    }
    return through >= Math.min(video.duration - .04, this.line.end + .12);
  }

  ready(media) {
    const v = media.video;
    if (this.state === 'ended' || !media.ready || v.seeking || v.readyState < 2) return;
    if (v.currentTime < this.line.start - .05 || v.currentTime >= this.line.end) {
      return this.finish(media);
    }
    v.style.visibility = '';
    if (media.stream && !media.buffered) {
      // Short lines can straddle a keyframe boundary. Keep the first frame
      // visible but delay audio until both sides of the line are available.
      if (!this.isLineBuffered()) return;
      media.buffered = true;
      media.stream.stopLoad();
    }
    media.inRange = true;
    if (this.wanted && v.paused && !media.starting) this.start(media);
  }

  start(media) {
    const video = media.video;
    if (document.hidden) return this.pause();
    video.playbackRate = this.rate;
    video.muted = this.muted;
    media.starting = true;
    video.play().catch(error => {
      if (this.media !== media || !this.wanted || error?.name === 'AbortError') return;
      if (error?.name === 'NotAllowedError') {
        this.pause();
        this.status('blocked');
      } else this.fail('Couldn’t start this line.');
    }).finally(() => { media.starting = false; });
  }

  watch(media) {
    this.clearClock();
    if (!this.wanted || this.media !== media || document.hidden) return;
    const { start, end } = this.line;
    const v = media.video;
    if (!v.seeking) {
      const now = v.currentTime;
      if (now >= end || now < start - .05) return this.finish(media);
      this.onProgress(Math.max(0, now - start));
      // A second clock protects the end while animation frames are delayed.
      this.boundary = setTimeout(() => this.watch(media), Math.max(4, (end - now) * 1000 / this.rate));
    }
    this.tick = requestAnimationFrame(() => this.watch(media));
  }

  finish(media) {
    if (this.media !== media || !media.inRange || !this.wanted) return;
    // Disarm every resume path before pause can dispatch another media event.
    this.wanted = false;
    this.clearClock();
    media.video.pause();
    this.onProgress(this.line.end - this.line.start);
    this.status('ended');
  }

  pause() {
    this.wanted = false;
    this.clearClock();
    if (!this.media || this.state === 'ended') return;
    this.status('paused');
    this.media.video.pause();
  }

  play(fromStart = false) {
    if (document.hidden) return;
    const media = this.media;
    if (!media) return this.select(this.line);
    this.wanted = true;
    if (!media.inRange) return this.status('loading');
    const video = media.video;
    if (fromStart || this.state === 'ended' || video.ended ||
        video.currentTime >= this.line.end || video.currentTime < this.line.start - .05) {
      this.clearClock();
      this.onProgress(0);
      video.currentTime = this.line.start;
    }
    if (!video.paused) return this.watch(media);
    this.status('loading');
    this.start(media);
  }

  replay() {
    this.play(true);
  }

  setMuted(value) {
    this.muted = value;
    if (this.media) this.media.video.muted = value;
  }

  setRate(value) {
    this.rate = value;
    if (this.media) this.media.video.playbackRate = value;
  }
}
