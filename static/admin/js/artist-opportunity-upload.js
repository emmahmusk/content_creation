(function () {
  const root = document.getElementById('artist-image-upload');
  if (!root) return;
  const input = document.getElementById('artist-image-file');
  const button = document.getElementById('artist-image-upload-button');
  const status = document.getElementById('artist-image-upload-status');
  const preview = document.getElementById('artist-image-upload-preview');
  const imageUrl = document.getElementById('id_image_url');
  const allowed = new Set(['image/jpeg', 'image/png', 'image/webp']);

  button.addEventListener('click', async function () {
    const file = input.files && input.files[0];
    if (!file) { status.textContent = 'Choose an image first.'; return; }
    if (!allowed.has(file.type) || file.size > 8 * 1024 * 1024) {
      status.textContent = 'Choose a JPG, PNG or WebP image smaller than 8 MB.';
      return;
    }
    const csrf = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (!csrf) { status.textContent = 'Reload this page and try again.'; return; }
    button.disabled = true;
    status.textContent = 'Preparing a secure upload…';
    try {
      const ticketResponse = await fetch(root.dataset.signatureUrl, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
        credentials: 'same-origin',
        body: JSON.stringify({filename: file.name, size: file.size, content_type: file.type})
      });
      const ticket = await ticketResponse.json();
      if (!ticketResponse.ok) throw new Error(ticket.error || 'Could not prepare the upload.');

      status.textContent = 'Uploading directly to Cloudinary…';
      const data = new FormData();
      data.append('file', file);
      data.append('api_key', ticket.api_key);
      data.append('signature', ticket.signature);
      Object.entries(ticket.params).forEach(([key, value]) => data.append(key, String(value)));
      const uploadResponse = await fetch(ticket.upload_url, {method: 'POST', body: data});
      const uploaded = await uploadResponse.json();
      if (!uploadResponse.ok) throw new Error(uploaded.error?.message || 'Cloudinary could not complete the image upload.');
      const expectedPrefix = `https://res.cloudinary.com/${ticket.cloud_name}/image/upload/`;
      if (!uploaded.secure_url?.startsWith(expectedPrefix) || uploaded.public_id !== ticket.params.public_id) {
        throw new Error('Cloudinary returned an unexpected image. The artist record was not changed.');
      }
      imageUrl.value = uploaded.secure_url;
      imageUrl.dispatchEvent(new Event('input', {bubbles: true}));
      imageUrl.dispatchEvent(new Event('change', {bubbles: true}));
      preview.src = uploaded.secure_url;
      preview.hidden = false;
      status.textContent = 'Image uploaded. Save the artist record to publish the image.';
    } catch (error) {
      status.textContent = error.message || 'The upload failed. Please try again.';
    } finally {
      button.disabled = false;
    }
  });
}());
