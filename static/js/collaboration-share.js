(() => {
  const root = document.querySelector('[data-collaboration-share]');
  if (!root) return;
  const { shareUrl: url, first, second, kind, reasons, venue, topic, firstImage, secondImage, firstCredit, secondCredit } = root.dataset;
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

  function wrap(ctx, value, width, maxLines) {
    const lines = [];
    let line = '';
    for (const word of value.trim().split(/\s+/)) {
      const next = line ? `${line} ${word}` : word;
      if (line && ctx.measureText(next).width > width) { lines.push(line); line = word; }
      else line = next;
    }
    if (line) lines.push(line);
    if (lines.length > maxLines) { lines[maxLines - 1] = `${lines.slice(maxLines - 1).join(' ')}…`; lines.length = maxLines; }
    return lines.map(text => {
      while (text.length > 1 && ctx.measureText(text).width > width) text = `${text.slice(0, -2)}…`;
      return text;
    });
  }

  function rounded(ctx, x, y, width, height, radius, fill, stroke) {
    ctx.beginPath(); ctx.roundRect(x, y, width, height, radius);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.stroke(); }
  }

  function loadPortrait(src) {
    return new Promise(resolve => {
      if (!src) { resolve(null); return; }
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = () => resolve(null);
      image.src = src;
    });
  }

  function portrait(ctx, image, name, x, y, radius, accent) {
    ctx.save();
    ctx.beginPath(); ctx.arc(x, y, radius, 0, Math.PI * 2); ctx.clip();
    if (image) {
      const scale = Math.max(radius * 2 / image.width, radius * 2 / image.height);
      const width = image.width * scale, height = image.height * scale;
      ctx.drawImage(image, x - width / 2, y - height / 2, width, height);
    } else {
      const fill = ctx.createLinearGradient(x - radius, y - radius, x + radius, y + radius);
      fill.addColorStop(0, '#273342'); fill.addColorStop(1, '#10131b');
      ctx.fillStyle = fill; ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
      ctx.fillStyle = accent; ctx.font = '700 86px Arial, sans-serif'; ctx.textAlign = 'center';
      ctx.fillText(name.trim().charAt(0).toUpperCase() || '?', x, y + 30);
    }
    ctx.restore();
    ctx.strokeStyle = accent; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.arc(x, y, radius + 3, 0, Math.PI * 2); ctx.stroke();
  }

  const downloadButton = root.querySelector('[data-share-download]');
  downloadButton.addEventListener('click', async () => {
    downloadButton.disabled = true;
    announce('Preparing your card…');
    const [firstPortrait, secondPortrait] = await Promise.all([loadPortrait(firstImage), loadPortrait(secondImage)]);
    const canvas = document.createElement('canvas');
    canvas.width = 1200; canvas.height = 630;
    const ctx = canvas.getContext('2d');
    const accent = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#55c7bf';
    const bg = ctx.createLinearGradient(0, 0, 1200, 630);
    bg.addColorStop(0, '#0b0d14'); bg.addColorStop(1, '#1b1b27');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, 1200, 630);
    ctx.lineWidth = 2; rounded(ctx, 25, 25, 1150, 580, 30, null, '#ffffff24');

    rounded(ctx, 59, 54, 34, 34, 10, accent);
    ctx.fillStyle = '#101116'; ctx.font = '800 24px Arial, sans-serif'; ctx.textAlign = 'center'; ctx.fillText('K', 76, 80);
    ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; ctx.font = '700 27px Arial, sans-serif'; ctx.fillText('Kraftaa.', 106, 80);
    ctx.fillStyle = '#ffffff83'; ctx.font = '700 17px Arial, sans-serif'; ctx.textAlign = 'right'; ctx.fillText('A FAN-MADE POSSIBILITY', 1140, 78); ctx.textAlign = 'left';
    ctx.strokeStyle = '#ffffff25'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(60, 108); ctx.lineTo(1140, 108); ctx.stroke();

    const panel = ctx.createLinearGradient(60, 140, 570, 515);
    panel.addColorStop(0, '#1d2230'); panel.addColorStop(1, '#11131c');
    rounded(ctx, 60, 139, 530, 397, 25, panel, '#ffffff24');
    ctx.save(); ctx.strokeStyle = accent; ctx.globalAlpha = .26; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.ellipse(325, 326, 235, 112, -.25, 0, Math.PI * 2); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(325, 326, 235, 112, .25, 0, Math.PI * 2); ctx.stroke(); ctx.restore();
    portrait(ctx, firstPortrait, first, 195, 313, 94, accent);
    portrait(ctx, secondPortrait, second, 455, 313, 94, accent);
    rounded(ctx, 299, 287, 52, 52, 18, '#101116', accent);
    ctx.fillStyle = accent; ctx.textAlign = 'center'; ctx.font = '700 32px Arial, sans-serif'; ctx.fillText('×', 325, 323);
    ctx.fillStyle = '#fff'; ctx.font = '700 20px Arial, sans-serif';
    wrap(ctx, first, 220, 2).forEach((line, i) => ctx.fillText(line, 195, 455 + i * 23));
    wrap(ctx, second, 220, 2).forEach((line, i) => ctx.fillText(line, 455, 455 + i * 23));
    ctx.textAlign = 'left';

    ctx.fillStyle = accent; ctx.font = '700 17px Arial, sans-serif'; ctx.fillText(kind.toUpperCase(), 638, 165);
    const fontSize = title.length > 38 ? 47 : title.length > 25 ? 54 : 66;
    ctx.font = `700 ${fontSize}px Arial, sans-serif`;
    const nameLines = wrap(ctx, title, 505, 3);
    ctx.fillStyle = '#fff';
    nameLines.forEach((line, i) => ctx.fillText(line, 638, 241 + i * (fontSize + 4)));
    let detailY = Math.max(332, 241 + nameLines.length * (fontSize + 4) - 18);
    const details = [];
    if (reasons) details.push(reasons);
    if (topic) details.push(`TOPIC  ${topic}`);
    if (venue) details.push(`VENUE  ${venue}`);
    ctx.font = '600 20px Arial, sans-serif';
    for (const detail of details.slice(0, 2)) {
      const lines = wrap(ctx, detail, 476, 2);
      const height = 22 + lines.length * 26;
      if (detailY + height > 527) break;
      rounded(ctx, 638, detailY - 28, 500, height, 13, '#ffffff0c', '#ffffff30');
      ctx.fillStyle = '#f1f2f5'; lines.forEach((line, i) => ctx.fillText(line, 652, detailY + i * 26));
      detailY += height + 12;
    }
    if (detailY < 415) {
      ctx.strokeStyle = '#ffffff24'; ctx.beginPath(); ctx.moveTo(638, 412); ctx.lineTo(1138, 412); ctx.stroke();
      ctx.fillStyle = '#fff'; ctx.font = '700 27px Arial, sans-serif'; ctx.fillText('The idea is on the board.', 638, 459);
      ctx.fillStyle = '#ffffffa8'; ctx.font = '20px Arial, sans-serif'; ctx.fillText('Bring your people into the vote.', 638, 495);
    }

    ctx.strokeStyle = '#ffffff28'; ctx.beginPath(); ctx.moveTo(60, 553); ctx.lineTo(1140, 553); ctx.stroke();
    ctx.fillStyle = accent; ctx.font = '700 22px Arial, sans-serif'; ctx.fillText('SEE THE IDEA  ·  CAST YOUR VOTE ON KRAFTAA', 63, 584);
    const credits = [firstCredit, secondCredit].filter(Boolean);
    if (credits.length) {
      ctx.fillStyle = '#ffffff94'; ctx.font = '14px Arial, sans-serif'; ctx.textAlign = 'right';
      wrap(ctx, `Portraits: ${credits.join(' / ')}`, 490, 2).forEach((line, i) => ctx.fillText(line, 1138, 576 + i * 16));
      ctx.textAlign = 'left';
    }
    canvas.toBlob(blob => {
      downloadButton.disabled = false;
      if (!blob) { announce('The card could not be downloaded. Try again.'); return; }
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = objectUrl; link.download = 'kraftaa-community-idea.png'; link.click();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 30000);
      announce('Card downloaded. Share it with your link.');
    }, 'image/png');
  });
})();
