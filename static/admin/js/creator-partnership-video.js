(() => {
  'use strict';
  const button = document.getElementById('partnership-video-upload');
  if (!button) return;
  const fileInput = document.getElementById('partnership-video-file');
  const status = document.getElementById('partnership-video-status');
  const cancel = document.getElementById('partnership-video-cancel');
  const progress = document.getElementById('partnership-video-progress');
  const form = button.closest('form');
  const fields = ['id_cloudinary_public_id', 'id_video_url'].map(id => document.getElementById(id));
  const extensions = new Set(fileInput.dataset.extensions.split(','));
  const maximum = Number(fileInput.dataset.maxBytes);
  let busy = false, cancelled = false, xhr = null, controller = null, session = null;
  const set = message => { status.textContent = message; };
  const failure = (message, retryable = false, retryAfter = 0) => Object.assign(new Error(message), {retryable, retryAfter});
  const checkCancelled = () => {
    if (cancelled) throw failure('Upload cancelled. You can retry to resume in this page.');
  };
  const pause = milliseconds => new Promise((resolve, reject) => {
    const signal = controller.signal;
    const onAbort = () => { clearTimeout(timer); reject(failure('Upload cancelled. You can retry to resume in this page.')); };
    const timer = setTimeout(() => { signal.removeEventListener('abort', onAbort); resolve(); }, milliseconds);
    if (signal.aborted) onAbort();
    else signal.addEventListener('abort', onAbort, {once: true});
  });
  const providerError = (code, detail) => {
    const context = detail ? ` Cloudinary: ${String(detail).slice(0, 350)}` : '';
    if (code === 401 || code === 403) return failure('Cloudinary rejected the credentials or signature. Retry; if it persists, check this environment’s Cloudinary credentials, server clock and upload restrictions.' + context);
    if (code === 404) return failure('The Cloudinary upload endpoint was not found. Check the configured Cloudinary cloud name.' + context);
    if (code === 413 || /too large|maximum.*size|file size|size.*limit/i.test(detail || '')) return failure('This video exceeds your Cloudinary plan’s size or processing limit. Export a smaller video or increase the account limit.' + context);
    if (/quota|credits|limit exceeded/i.test(detail || '') && code !== 429) return failure('Cloudinary’s account quota has been reached. Check the account usage before retrying.' + context);
    if (code === 408 || code === 420 || code === 423 || code === 429 || code >= 500) return failure('Cloudinary is temporarily unavailable or still processing. Retry this upload.' + context, true);
    if (/upload.*(expired|not found)|offset|content.range|out of order/i.test(detail || '')) return Object.assign(failure('Cloudinary’s partial upload session ended. Retry to start a fresh upload.' + context), {restart: true});
    return Object.assign(failure('Cloudinary could not process this video. Re-export as MP4 with H.264 video and AAC audio, then try again.' + context), {restart: true});
  };
  const retry = async action => {
    for (let attempt = 0; ; attempt++) {
      checkCancelled();
      try { return await action(); }
      catch (error) {
        checkCancelled();
        if (!error.retryable || attempt >= 2) throw error;
        set(`Connection or service interrupted. Retrying (${attempt + 1}/2)…`);
        await pause(Math.max(1000 * (2 ** attempt), Math.min(30000, error.retryAfter || 0)));
      }
    }
  };
  const prepare = async file => {
    let response;
    const timeout = setTimeout(() => controller.abort(), 30000);
    try {
      response = await fetch(button.dataset.signatureUrl, {
        method: 'POST', credentials: 'same-origin', signal: controller.signal,
        headers: {'Accept': 'application/json', 'Content-Type': 'application/json',
          'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]')?.value || ''},
        body: JSON.stringify({filename: file.name, size: file.size, upload_token: session?.configuration?.upload_token})
      });
    } catch (error) {
      checkCancelled();
      throw failure(error.name === 'AbortError' ? 'Preparing the upload timed out. Check your connection and retry.' : 'Could not reach the upload service. Check your connection and retry.');
    } finally { clearTimeout(timeout); }
    if (response.redirected || response.status === 401) throw failure('Your session has expired. Sign in again and reload this page.');
    let data;
    try { data = await response.json(); }
    catch (error) {
      if (response.status === 403) throw failure('The security check failed. Reload this page, sign in if needed, and try again.');
      throw failure(`The upload service returned an unexpected response (HTTP ${response.status}). Reload the page; if this persists, check the upload route and server logs.`);
    }
    if (!response.ok) throw failure(data?.error || `Could not prepare the upload (HTTP ${response.status}).`);
    const expectedUrl = `https://api.cloudinary.com/v1_1/${data?.cloud_name}/video/upload`;
    if (!data?.params?.public_id || !data.signature || !data.api_key || !data.upload_token ||
        data.upload_url !== expectedUrl || !Number.isSafeInteger(data.max_bytes) || data.max_bytes <= 0 ||
        !Number.isSafeInteger(data.chunk_bytes) || data.chunk_bytes < 5_000_000 || data.chunk_bytes > 20_000_000 ||
        !Number.isSafeInteger(data.params.timestamp) || !data.params.eager) {
      throw failure('The upload configuration is incomplete. Reload the page and try again.');
    }
    if (file.size > data.max_bytes) throw failure('The video exceeds the configured upload size limit. Choose a smaller export.');
    return data;
  };
  const sendChunk = (file, start, end) => new Promise((resolve, reject) => {
    checkCancelled();
    const configuration = session.configuration;
    const body = new FormData();
    Object.entries(configuration.params).forEach(([key, value]) => body.append(key, String(value)));
    body.append('api_key', configuration.api_key);
    body.append('signature', configuration.signature);
    body.append('file', file.slice(start, end), file.name);
    const request = new XMLHttpRequest(); xhr = request;
    request.open('POST', configuration.upload_url);
    // The final response also waits for Cloudinary's browser-safe MP4 conversion.
    request.timeout = 600000;
    request.setRequestHeader('X-Unique-Upload-Id', configuration.params.public_id.split('/').pop());
    request.setRequestHeader('Content-Range', `bytes ${start}-${end - 1}/${file.size}`);
    request.upload.onprogress = event => {
      if (!event.lengthComputable) return;
      const sent = Math.min(end - start, (end - start) * event.loaded / event.total);
      progress.value = Math.min(99, Math.floor((start + sent) / file.size * 100));
      set(start + sent >= file.size ? 'Transfer complete. Cloudinary is checking and converting the video to MP4…' : `Uploading video… ${progress.value}%`);
    };
    request.onload = () => {
      let result;
      try { result = JSON.parse(request.responseText); }
      catch (error) { reject(failure(`Cloudinary returned an unreadable response (HTTP ${request.status}). Retry the upload.`, request.status >= 500)); return; }
      if (request.status < 200 || request.status >= 300 || result?.error) {
        const error = providerError(request.status, result?.error?.message);
        error.retryAfter = Number(request.getResponseHeader('Retry-After')) * 1000;
        reject(error); return;
      }
      if (!result || typeof result !== 'object' || Array.isArray(result)) { reject(failure('Cloudinary returned an incomplete upload response. Retry the upload.')); return; }
      resolve(result);
    };
    request.onerror = () => reject(failure('The connection to Cloudinary was interrupted. Check your connection and retry.', true));
    request.ontimeout = () => reject(failure('Cloudinary’s upload or conversion timed out. Retry, or export a smaller H.264 MP4.', true));
    request.onabort = () => reject(failure('Upload cancelled. You can retry to resume in this page.'));
    request.send(body);
  });
  const playbackUrl = result => {
    const configuration = session.configuration;
    // Single-chunk uploads can omit `done`; require complete asset metadata either way.
    if (result.done === false || result.public_id !== configuration.params.public_id ||
        result.resource_type !== 'video' || !(result.width > 0 && result.height > 0) || result.bytes !== session.file.size) {
      throw failure('Cloudinary has not confirmed the complete video. Retry before saving.');
    }
    const rendition = Array.isArray(result.eager) && result.eager.find(item => item && item.format === 'mp4' && item.secure_url && !item.error && (!item.status || item.status === 'complete'));
    if (!rendition) throw failure('The video uploaded, but the browser-compatible MP4 conversion failed. Check Cloudinary’s processing limits or re-export as H.264/AAC MP4, then retry.');
    let url;
    try { url = new URL(rendition.secure_url); }
    catch (error) { throw failure('Cloudinary did not return a valid secure MP4 URL. The video has not been changed.'); }
    if (url.protocol !== 'https:' || url.hostname !== 'res.cloudinary.com' ||
        !url.pathname.startsWith(`/${configuration.cloud_name}/video/upload/`) || !url.pathname.endsWith('.mp4')) {
      throw failure('Cloudinary did not return a valid secure MP4 URL. The video has not been changed.');
    }
    return url.href;
  };
  form.addEventListener('submit', event => {
    if (busy) { event.preventDefault(); event.stopImmediatePropagation(); set('Wait for the video upload and conversion to finish, or cancel the upload before saving.'); }
  }, true);
  window.addEventListener('beforeunload', event => {
    if (busy) { event.preventDefault(); event.returnValue = ''; }
  });
  fileInput.addEventListener('change', () => {
    if (busy) return;
    session = null; progress.hidden = true; progress.value = 0;
    button.textContent = 'Upload to Cloudinary'; set('');
  });
  cancel.addEventListener('click', () => {
    if (!busy) return;
    cancelled = true; controller?.abort(); xhr?.abort();
  });
  button.addEventListener('click', async () => {
    if (busy) return;
    const file = fileInput.files?.[0];
    if (!file) { set('Choose a video first.'); return; }
    // Many valid MKV/AVI/MXF/TS files have an empty or application/* browser MIME type.
    const extension = file.name.split('.').pop().toLowerCase();
    if (!extensions.has(extension)) { set('Unsupported file extension. Choose a video, or re-export as MP4 with H.264 video and AAC audio.'); return; }
    if (!file.size) { set('This file is empty. Choose a non-empty video.'); return; }
    if (!Number.isSafeInteger(file.size) || file.size > maximum) { set(`This video exceeds the ${Math.round(maximum / 1024 / 1024)} MB upload limit. Choose a smaller export.`); return; }
    if (session?.file === file && session.complete) { set('This video is already uploaded and converted. Click “Save” to publish it.'); return; }
    if (session?.file !== file) session = {file, start: 0, configuration: null, complete: false, result: null};
    busy = true; cancelled = false; controller = new AbortController();
    const controls = [...form.querySelectorAll('[type=submit], .submit-row input, .submit-row a, #id_cloudinary_public_id, #id_video_url')];
    const previous = controls.map(control => control.disabled);
    controls.forEach(control => { control.disabled = true; });
    fileInput.disabled = true; button.disabled = true; cancel.hidden = false;
    progress.hidden = false; progress.value = Math.min(99, Math.floor(session.start / file.size * 100));
    try {
      if (fields.some(field => !field)) throw failure('The video form is incomplete. Reload the page and try again.');
      set(session.start ? 'Resuming video upload…' : 'Preparing secure upload…');
      let url;
      for (let recovery = 0; ; recovery++) {
        session.configuration = await prepare(file);
        checkCancelled();
        while (session.start < file.size) {
          if (Date.now() / 1000 - session.configuration.params.timestamp > 45 * 60) session.configuration = await prepare(file);
          const end = Math.min(file.size, session.start + session.configuration.chunk_bytes);
          const result = await retry(() => sendChunk(file, session.start, end));
          checkCancelled();
          if (end < file.size && (result.done !== false || (result.bytes !== undefined && result.bytes !== end))) {
            throw Object.assign(failure('Cloudinary returned an unexpected chunk acknowledgement. Retry the upload.'), {restart: true});
          }
          if (end === file.size) session.result = result;
          // Keep the final chunk resumable until the complete response is validated.
          if (end < file.size) session.start = end;
          else break;
        }
        // Cloudinary may start a new partial session if a completed final chunk is
        // replayed after its response was lost. Restart once with a fresh asset ID.
        if (session.result?.done === false && recovery === 0) {
          session.start = 0; session.configuration = null; session.result = null; progress.value = 0;
          set('Cloudinary could not confirm the interrupted transfer. Restarting the upload safely…');
          continue;
        }
        try { url = playbackUrl(session.result); }
        catch (error) { error.restart = true; throw error; }
        break;
      }
      checkCancelled();
      fields[0].value = session.result.public_id;
      fields[1].value = url;
      const youtubeField = document.getElementById('id_youtube_url');
      if (youtubeField) youtubeField.value = '';
      fields.forEach(field => field.dispatchEvent(new Event('change', {bubbles: true})));
      session.complete = true; progress.value = 100;
      button.textContent = 'Uploaded';
      set('Upload and MP4 conversion complete. Click “Save” to publish this video on the playbook.');
    } catch (error) {
      if (error.restart && !cancelled) { session.start = 0; session.configuration = null; session.result = null; }
      button.textContent = 'Retry upload';
      set((cancelled ? 'Upload cancelled. Retry to resume in this page.' : error.message || 'The upload failed. Please retry.') + ' The published video has not been changed.');
    } finally {
      busy = false; xhr = null; controller = null;
      controls.forEach((control, index) => { control.disabled = previous[index]; });
      fileInput.disabled = false; button.disabled = false; cancel.hidden = true;
    }
  });
})();
