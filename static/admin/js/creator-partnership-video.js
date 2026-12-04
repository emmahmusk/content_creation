(() => {
  const button = document.getElementById('partnership-video-upload');
  if (!button) return;
  const fileInput = document.getElementById('partnership-video-file');
  const status = document.getElementById('partnership-video-status');
  const set = (message) => { status.textContent = message; };
  button.addEventListener('click', async () => {
    const file = fileInput.files && fileInput.files[0];
    if (!file) { set('Choose a video first.'); return; }
    if (!file.type.startsWith('video/')) { set('Choose a supported video file.'); return; }
    button.disabled = true;
    try {
      set('Preparing secure upload…');
      const csrf = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
      const signed = await fetch('/admin/creator-partnerships/upload-signature/', {
        method: 'POST', headers: {'Content-Type':'application/json','X-CSRFToken':csrf},
        body: JSON.stringify({filename:file.name})
      });
      const params = await signed.json();
      if (!signed.ok) throw new Error(params.error || 'Could not prepare the upload.');
      set('Uploading directly to Cloudinary…');
      const data = new FormData(); data.append('file', file);
      for (const [key,value] of Object.entries(params)) data.append(key,value);
      const resultResponse = await fetch(`https://api.cloudinary.com/v1_1/${params.cloud_name}/video/upload`, {method:'POST',body:data});
      const result = await resultResponse.json();
      if (!resultResponse.ok) throw new Error(result.error?.message || 'Cloudinary upload failed.');
      document.getElementById('id_cloudinary_public_id').value = result.public_id;
      document.getElementById('id_video_url').value = result.secure_url;
      set('Upload complete. Click “Save” below to publish this video on the playbook.');
    } catch (error) {
      set(error.message || 'Upload failed. Your previous playbook video remains active.');
    } finally { button.disabled = false; }
  });
})();
