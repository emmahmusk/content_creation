const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../static/admin/js/creator-partnership-video.js'), 'utf8');
const publicId = 'kraftaa/creator-partnerships/introduction-unique';
const mp4 = `https://res.cloudinary.com/test-cloud/video/upload/ac_aac,f_mp4,vc_h264/v1/${publicId}.mp4`;

function setup(options = {}) {
  const state = {requests: [], fetches: [], effects: [], timers: [], pending: null};
  const element = extra => ({disabled: false, hidden: false, value: '', textContent: '', handlers: {},
    addEventListener(name, fn) { this.handlers[name] = fn; },
    dispatchEvent(event) { state.effects.push(event.type); }, ...extra});
  const file = {name: options.name || 'film.mp4', type: options.mime ?? 'video/mp4', size: options.size ?? 7_000_000,
    slice(start, end) { return {start, end}; }};
  const input = element({files: options.noFile ? [] : [file], dataset: {extensions: 'mp4,m4v,mov,webm,mkv,avi,wmv,flv,mpeg,mpg,mpe,m2v,ts,m2ts,mts,mxf,ogv,3gp,3g2', maxBytes: '1000000000'}});
  const status = element(), progress = element({hidden: true, value: 0}), cancel = element({hidden: true});
  const id = element({value: 'previous-id'}), url = element({value: 'https://previous/video.mp4'});
  const submit = element(), wasDisabled = element({disabled: true});
  const form = element({querySelectorAll: () => [submit, wasDisabled, id, url]});
  const button = element({dataset: {signatureUrl: '/admin/creator-partnerships/upload-signature/'}, closest: () => form});
  const window = element();
  const elements = {'partnership-video-upload': button, 'partnership-video-file': input,
    'partnership-video-status': status, 'partnership-video-progress': progress, 'partnership-video-cancel': cancel,
    'id_cloudinary_public_id': id, 'id_video_url': url};
  class Body { constructor() { this.fields = new Map(); } append(key, value) { this.fields.set(key, value); } }
  function resultFor(request) {
    const end = Number(request.headers['Content-Range'].match(/-(\d+)\//)[1]) + 1;
    return end < file.size ? {done: false} : {done: true, public_id: publicId, resource_type: 'video',
      width: 320, height: 180, bytes: file.size, eager: [{format: 'mp4', secure_url: mp4}], ...options.result};
  }
  class Xhr {
    constructor() { this.headers = {}; this.upload = {}; state.requests.push(this); }
    open(method, url) { this.method = method; this.url = url; }
    setRequestHeader(key, value) { this.headers[key] = value; }
    getResponseHeader() { return options.retryAfter || null; }
    send(body) {
      this.body = body;
      const index = state.requests.length - 1;
      const run = () => {
        const response = options.responses?.[index] || {};
        if (response.network) return this.onerror();
        if (response.timeout) return this.ontimeout();
        if (response.cancel) return cancel.handlers.click();
        this.upload.onprogress({lengthComputable: true, loaded: 1, total: 1});
        this.status = response.status || 200;
        this.responseText = response.html ? '<!doctype html>' : JSON.stringify(response.body || resultFor(this));
        this.onload();
      };
      if (options.hold) state.pending = run;
      else queueMicrotask(run);
    }
    abort() { this.onabort(); }
  }
  const configuration = {params: {public_id: publicId, timestamp: Math.floor(Date.now() / 1000),
    eager: 'ac_aac,f_mp4,vc_h264', eager_async: 'false', overwrite: 'false'},
    api_key: 'public', signature: 'signature', cloud_name: 'test-cloud',
    upload_url: 'https://api.cloudinary.com/v1_1/test-cloud/video/upload', chunk_bytes: 6_000_000,
    max_bytes: 1_000_000_000, upload_token: 'owner-ticket', ...options.configuration};
  let timerId = 0;
  vm.runInNewContext(script, {document: {getElementById: id => elements[id], querySelector: () => ({value: 'csrf'})},
    window, FormData: Body, XMLHttpRequest: Xhr, AbortController, URL, Event,
    setTimeout(fn, ms) { const id = ++timerId; state.timers.push(ms); if (ms < 30000) queueMicrotask(fn); return id; }, clearTimeout() {},
    fetch: async (url, args) => {
      state.fetches.push({url, args});
      if (options.fetchError) throw options.fetchError;
      return {ok: !(options.signatureStatus >= 400), status: options.signatureStatus || 200,
        redirected: options.redirected || false,
        json: async () => { if (options.signatureHtml) throw new SyntaxError('Unexpected token <'); return options.signatureBody || configuration; }};
    }});
  return {state, file, input, status, progress, cancel, id, url, button, submit, wasDisabled, form, window,
    click: () => button.handlers.click()};
}
const unchanged = c => { assert.equal(c.id.value, 'previous-id'); assert.equal(c.url.value, 'https://previous/video.mp4'); };

test('chunks complete and conversion succeeds before updating the form', async () => {
  const c = setup(); await c.click();
  assert.equal(c.state.requests.length, 2);
  assert.equal(c.state.requests[0].headers['Content-Range'], 'bytes 0-5999999/7000000');
  assert.equal(c.state.requests[1].headers['Content-Range'], 'bytes 6000000-6999999/7000000');
  assert.equal(c.state.requests[0].headers['X-Unique-Upload-Id'], c.state.requests[1].headers['X-Unique-Upload-Id']);
  assert.equal(c.state.requests[0].body.fields.get('eager'), 'ac_aac,f_mp4,vc_h264');
  assert.equal(c.state.requests[0].body.fields.has('cloud_name'), false);
  assert.equal(c.state.fetches[0].args.headers['X-CSRFToken'], 'csrf');
  assert.equal(c.url.value, mp4); assert.equal(c.progress.value, 100);
  assert.equal(c.submit.disabled, false); assert.equal(c.wasDisabled.disabled, true);
  assert.match(c.status.textContent, /conversion complete/);
  await c.click(); assert.equal(c.state.requests.length, 2);
});

test('single-chunk response without a done flag is accepted only with complete video metadata', async () => {
  const c = setup({size: 10000, result: {done: undefined}}); await c.click();
  assert.equal(c.url.value, mp4); assert.equal(c.state.requests.length, 1);
});

test('accepts common formats with empty or application MIME types and mixed-case extensions', async () => {
  for (const name of ['film.MOV', 'film.mkv', 'film.avi', 'film.webm', 'film.wmv', 'film.flv', 'film.mpeg', 'film.mpg', 'film.ts', 'film.mxf', 'film.ogv', 'film.3gp', 'film.m4v']) {
    const c = setup({name, mime: ''}); await c.click(); assert.equal(c.url.value, mp4, name);
  }
  const c = setup({name: 'film.mkv', mime: 'application/octet-stream'}); await c.click(); assert.equal(c.url.value, mp4);
});

test('missing empty oversize and unsupported selections do not start requests', async () => {
  for (const options of [{noFile: true}, {size: 0}, {size: 1_000_000_001}, {name: 'file.exe'}, {name: 'playlist.m3u8'}, {name: 'audio.mp3'}]) {
    const c = setup(options); await c.click(); assert.equal(c.state.fetches.length, 0); unchanged(c);
  }
});

test('signature HTML, CSRF, login redirects, and configuration failures have readable messages', async () => {
  for (const [options, pattern] of [
    [{signatureHtml: true, signatureStatus: 404}, /unexpected response.*404/],
    [{signatureHtml: true, signatureStatus: 403}, /security check/],
    [{redirected: true, signatureHtml: true}, /session has expired/],
    [{signatureStatus: 401}, /session has expired/],
    [{signatureStatus: 503, signatureBody: {error: 'Cloudinary is not configured.'}}, /not configured/],
    [{configuration: {chunk_bytes: 0}}, /configuration is incomplete/],
    [{configuration: {upload_url: 'https://evil.example/'}}, /configuration is incomplete/],
    [{fetchError: new Error('network')}, /Could not reach/],
    [{fetchError: Object.assign(new Error(), {name: 'AbortError'})}, /timed out/],
  ]) {
    const c = setup(options); await c.click(); assert.match(c.status.textContent, pattern); unchanged(c);
    assert.equal(c.button.disabled, false); assert.equal(c.state.requests.length, 0);
  }
});

test('transient network, timeout, rate limits and server failures retry the same chunk', async () => {
  for (const response of [{network: true}, {timeout: true}, {status: 429, body: {error: {message: 'Try later'}}}, {status: 503, html: true}]) {
    const c = setup({responses: [response]}); await c.click();
    assert.equal(c.state.requests.length, 3);
    assert.equal(c.state.requests[0].headers['Content-Range'], c.state.requests[1].headers['Content-Range']);
    assert.equal(c.url.value, mp4);
  }
});

test('permanent provider errors do not retry and explain how to recover', async () => {
  for (const [status, message, pattern] of [[400, 'Invalid video', /Re-export/], [413, 'File too large', /plan/],
    [401, 'Invalid signature', /credentials/], [400, 'Account quota exceeded', /quota/]]) {
    const c = setup({responses: [{status, body: {error: {message}}}]}); await c.click();
    assert.equal(c.state.requests.length, 1); assert.match(c.status.textContent, pattern); unchanged(c);
  }
});

test('exhausted retries preserve acknowledged chunks and a manual retry resumes', async () => {
  const c = setup({responses: [{}, {network: true}, {network: true}, {network: true}]}); await c.click();
  assert.equal(c.state.requests.length, 4); unchanged(c);
  await c.click(); assert.equal(c.state.requests.length, 5);
  assert.equal(c.state.requests[4].headers['Content-Range'], 'bytes 6000000-6999999/7000000');
  assert.equal(JSON.parse(c.state.fetches[1].args.body).upload_token, 'owner-ticket');
  assert.equal(c.url.value, mp4);
});

test('expired provider upload session starts afresh on manual retry', async () => {
  const c = setup({responses: [{}, {status: 400, body: {error: {message: 'Upload session expired'}}}]});
  await c.click(); unchanged(c);
  assert.match(c.status.textContent, /session ended/);
  await c.click();
  assert.equal(c.state.requests[2].headers['Content-Range'], 'bytes 0-5999999/7000000');
  assert.equal(JSON.parse(c.state.fetches[1].args.body).upload_token, undefined);
  assert.equal(c.url.value, mp4);
});

test('lost final acknowledgement that creates a partial session restarts once with a fresh ticket', async () => {
  const c = setup({responses: [{}, {network: true}, {body: {done: false, bytes: 1_000_000}}]});
  await c.click();
  assert.equal(c.state.requests.length, 5);
  assert.equal(c.state.requests[2].headers['Content-Range'], 'bytes 6000000-6999999/7000000');
  assert.equal(c.state.requests[3].headers['Content-Range'], 'bytes 0-5999999/7000000');
  assert.equal(JSON.parse(c.state.fetches[1].args.body).upload_token, undefined);
  assert.equal(c.url.value, mp4);
});

test('incomplete, wrong, audio-only and unconverted responses never replace existing fields', async () => {
  for (const result of [{done: false}, {public_id: 'wrong'}, {resource_type: 'raw'}, {width: 0}, {bytes: 3},
    {eager: []}, {eager: {}}, {eager: [null]}, {eager: [{format: 'mp4', secure_url: 'invalid url'}]},
    {eager: [{format: 'mp4', error: 'conversion failed', secure_url: mp4}]},
    {eager: [{format: 'mp4', status: 'pending', secure_url: mp4}]},
    {eager: [{format: 'mp4', secure_url: 'https://evil.example/test.mp4'}]},
    {eager: [{format: 'mp4', secure_url: mp4.replace('https:', 'http:')}]},
    {eager: [{format: 'mp4', secure_url: mp4.replace('test-cloud/', 'other/')}]}]) {
    const c = setup({result}); await c.click(); unchanged(c); assert.notEqual(c.progress.value, 100);
  }
});

test('blocks submit, duplicate clicks and navigation while active; cancellation restores controls', async () => {
  const c = setup({hold: true}); const pending = c.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(c.submit.disabled, true); assert.equal(c.input.disabled, true);
  let prevented = 0;
  c.form.handlers.submit({preventDefault() { prevented++; }, stopImmediatePropagation() {}});
  c.window.handlers.beforeunload({preventDefault() { prevented++; }});
  assert.equal(prevented, 2);
  await c.click(); assert.equal(c.state.fetches.length, 1);
  c.cancel.handlers.click(); await pending; unchanged(c);
  assert.match(c.status.textContent, /cancelled/);
  assert.equal(c.submit.disabled, false); assert.equal(c.wasDisabled.disabled, true);
  assert.equal(c.button.disabled, false); assert.equal(c.cancel.hidden, true);
});

test('a new selection discards the previous upload session', async () => {
  const c = setup(); await c.click();
  c.input.files = [{...c.file, name: 'new.mov'}]; c.input.handlers.change();
  await c.click(); assert.equal(c.state.requests.length, 4);
  assert.equal(JSON.parse(c.state.fetches[1].args.body).upload_token, undefined);
});
