(() => {
  const root = document.querySelector('[data-collaboration-share]');
  if (!root) return;
  const { shareUrl: url, first, second, kind } = root.dataset;
  const title = `${first} × ${second}`;
  const message = `What if ${title} happened? See the idea and vote on Kraftaa.`;
  const status = root.querySelector('[data-share-status]');
  const announce = text => { status.textContent = text; };
  root.querySelector('[data-share-whatsapp]').href = `https://wa.me/?text=${encodeURIComponent(`${message} ${url}`)}`;
  root.querySelector('[data-share-x]').href = `https://twitter.com/intent/tweet?text=${encodeURIComponent(message)}&url=${encodeURIComponent(url)}`;
  root.querySelector('[data-share-facebook]').href = `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`;

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(url);
      announce('Link copied. Invite the room in.');
    } catch (_) {
      const input = root.querySelector('[data-share-link]');
      input.select();
      announce('Select and copy your link.');
    }
  }
  root.querySelector('[data-share-copy]').addEventListener('click', copyLink);
  root.querySelector('[data-share-native]').addEventListener('click', async () => {
    if (!navigator.share) { await copyLink(); return; }
    try { await navigator.share({ title: `${title} | Kraftaa`, text: message, url }); }
    catch (error) { if (error.name !== 'AbortError') announce('Sharing was not completed. You can copy the link instead.'); }
  });

  function drawWrapped(ctx, text, x, y, maxWidth, lineHeight, maxLines) {
    const lines = [];
    let line = '';
    for (const word of text.split(/\s+/)) {
      const next = line ? `${line} ${word}` : word;
      if (line && ctx.measureText(next).width > maxWidth) {
        lines.push(line);
        line = word;
      } else line = next;
    }
    if (line) lines.push(line);
    if (lines.length > maxLines) {
      lines[maxLines - 1] = `${lines.slice(maxLines - 1).join(' ')}…`;
      lines.length = maxLines;
    }
    lines.forEach((value, index) => {
      while (value.length > 1 && ctx.measureText(value).width > maxWidth) value = `${value.slice(0, -2)}…`;
      ctx.fillText(value, x, y + index * lineHeight);
    });
  }
  root.querySelector('[data-share-download]').addEventListener('click', () => {
    const canvas = document.createElement('canvas');
    canvas.width = 1200; canvas.height = 630;
    const ctx = canvas.getContext('2d');
    const bg = ctx.createLinearGradient(0, 0, 1200, 630);
    bg.addColorStop(0, '#101116'); bg.addColorStop(1, '#1c2f31');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, 1200, 630);
    ctx.strokeStyle = '#55c7bf55'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.ellipse(935, 280, 340, 140, -0.3, 0, Math.PI * 2); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(935, 280, 340, 140, 0.3, 0, Math.PI * 2); ctx.stroke();
    ctx.fillStyle = '#55c7bf'; ctx.font = '700 25px Arial, sans-serif'; ctx.fillText('KRAFTAA / COMMUNITY IDEA', 74, 85);
    ctx.fillStyle = '#fff';
    const nameSize = Math.max(38, Math.min(76, 92 - title.length * 0.58));
    ctx.font = `700 ${nameSize}px Arial, sans-serif`;
    drawWrapped(ctx, title, 74, 208, 1030, nameSize * 1.12, 4);
    ctx.fillStyle = '#c8d0d2'; ctx.font = '32px Arial, sans-serif'; ctx.fillText('What if they made it happen?', 74, 488);
    ctx.fillStyle = '#55c7bf'; ctx.font = '700 20px Arial, sans-serif'; ctx.fillText(`${kind.toUpperCase()}  ·  SEE THE IDEA AND VOTE`, 74, 538);
    ctx.fillStyle = '#fff'; ctx.font = '18px Arial, sans-serif';
    drawWrapped(ctx, url, 74, 580, 1050, 22, 2);
    canvas.toBlob(blob => {
      if (!blob) { announce('The card could not be downloaded. Try again.'); return; }
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = objectUrl; link.download = 'kraftaa-community-idea.png'; link.click();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 30000);
      announce('Card downloaded. Share it with your link.');
    }, 'image/png');
  });
})();
