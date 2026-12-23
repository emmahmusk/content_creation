(() => {
  const root = document.querySelector('[data-collaboration-share]');
  if (!root) return;
  const { shareUrl: url, first, second, kind, reasons, venue, topic, firstImage, secondImage, firstCredit, secondCredit } = root.dataset;
  const title = `${first} × ${second}`;
  const message = `What if ${title} happened? See the idea and vote on Kraftaa.`;
  const status = root.querySelector('[data-share-status]');
  const announce = text => { status.textContent = text; };
  const cardImages = { first: firstImage, second: secondImage };
  const cardCredits = { first: firstCredit, second: secondCredit };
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
      const style = getComputedStyle(document.documentElement);
      fill.addColorStop(0, style.getPropertyValue('--layer').trim() || '#273342');
      fill.addColorStop(1, style.getPropertyValue('--canvas').trim() || '#10131b');
      ctx.fillStyle = fill; ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
      ctx.fillStyle = accent; ctx.font = '700 86px Sora, sans-serif'; ctx.textAlign = 'center';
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
    await Promise.all([document.fonts.load('700 24px Sora'), document.fonts.load('600 64px Sora')]);
    const [firstPortrait, secondPortrait, wordmark] = await Promise.all([loadPortrait(cardImages.first), loadPortrait(cardImages.second), loadPortrait(root.dataset.wordmark)]);
    const canvas = document.createElement('canvas');
    canvas.width = 1200; canvas.height = 630;
    const ctx = canvas.getContext('2d');
    const theme = getComputedStyle(document.documentElement);
    const color = (name, fallback) => theme.getPropertyValue(name).trim() || fallback;
    const dark = document.documentElement.dataset.colorMode === 'dark';
    const accent = color('--accent', '#55c7bf');
    const ink = color('--text-primary', dark ? '#f7f7fa' : '#181820');
    const muted = color('--text-secondary', dark ? '#a5a5b0' : '#696975');
    const surface = color('--layer', dark ? '#181821' : '#ffffff');
    const canvasColor = color('--canvas', dark ? '#0d0f13' : '#f7f7f5');
    const rule = color('--rule', dark ? '#363640' : '#dedee5');
    const bg = ctx.createLinearGradient(0, 0, 1200, 630);
    bg.addColorStop(0, canvasColor); bg.addColorStop(1, surface);
    ctx.fillStyle = bg; ctx.fillRect(0, 0, 1200, 630);
    ctx.lineWidth = 2; rounded(ctx, 25, 25, 1150, 580, 30, null, rule);

    if (wordmark) {
      ctx.save();
      if (!dark) ctx.filter = 'brightness(0)';
      ctx.drawImage(wordmark, 59, 53, 182, 46);
      ctx.restore();
    }
    ctx.fillStyle = muted; ctx.font = '600 15px Sora, sans-serif'; ctx.textAlign = 'right'; ctx.fillText('A FAN-MADE POSSIBILITY', 1140, 78); ctx.textAlign = 'left';
    ctx.strokeStyle = rule; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(60, 108); ctx.lineTo(1140, 108); ctx.stroke();

    const panel = ctx.createLinearGradient(60, 140, 570, 515);
    panel.addColorStop(0, surface); panel.addColorStop(1, canvasColor);
    rounded(ctx, 60, 139, 530, 397, 25, panel, rule);
    ctx.save(); ctx.strokeStyle = accent; ctx.globalAlpha = .26; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.ellipse(325, 326, 235, 112, -.25, 0, Math.PI * 2); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(325, 326, 235, 112, .25, 0, Math.PI * 2); ctx.stroke(); ctx.restore();
    portrait(ctx, firstPortrait, first, 195, 313, 94, accent);
    portrait(ctx, secondPortrait, second, 455, 313, 94, accent);
    ctx.fillStyle = accent; ctx.textAlign = 'center'; ctx.font = '600 44px Sora, sans-serif'; ctx.fillText('×', 325, 326);
    ctx.fillStyle = ink; ctx.font = '600 18px Sora, sans-serif';
    wrap(ctx, first, 220, 2).forEach((line, i) => ctx.fillText(line, 195, 455 + i * 23));
    wrap(ctx, second, 220, 2).forEach((line, i) => ctx.fillText(line, 455, 455 + i * 23));
    ctx.textAlign = 'left';

    ctx.fillStyle = accent; ctx.font = '700 15px Sora, sans-serif'; ctx.fillText(kind.toUpperCase(), 638, 165);
    const fontSize = title.length > 38 ? 39 : title.length > 25 ? 45 : 57;
    ctx.font = `700 ${fontSize}px Sora, sans-serif`;
    const nameLines = wrap(ctx, title, 505, 3);
    ctx.fillStyle = ink;
    nameLines.forEach((line, i) => ctx.fillText(line, 638, 230 + i * (fontSize + 6)));
    let detailY = Math.max(395, 230 + (nameLines.length - 1) * (fontSize + 6) + 43);
    const details = [];
    if (reasons) details.push(reasons);
    if (topic) details.push(`TOPIC  ${topic}`);
    if (venue) details.push(`VENUE  ${venue}`);
    ctx.font = '600 18px Sora, sans-serif';
    for (const detail of details.slice(0, 2)) {
      const lines = wrap(ctx, detail, 490, 1);
      if (detailY + 28 > 481) break;
      ctx.fillStyle = muted; lines.forEach(line => ctx.fillText(line, 638, detailY));
      detailY += 29;
    }
    ctx.fillStyle = accent; ctx.font = '700 18px Sora, sans-serif';
    ctx.fillText('HIT THE LIKE BUTTON IF YOU SUPPORT THIS', 638, 520);

    ctx.strokeStyle = rule; ctx.beginPath(); ctx.moveTo(60, 553); ctx.lineTo(1140, 553); ctx.stroke();
    ctx.fillStyle = accent; ctx.font = '700 19px Sora, sans-serif'; ctx.fillText('SEE THE IDEA  ·  VOTE ON KRAFTAA', 63, 584);
    const credits = [cardCredits.first, cardCredits.second].filter(Boolean);
    if (credits.length) {
      ctx.fillStyle = muted; ctx.font = '12px Sora, sans-serif'; ctx.textAlign = 'right';
      wrap(ctx, `Portraits: ${credits.join(' / ')}`, 465, 2).forEach((line, i) => ctx.fillText(line, 1138, 576 + i * 15));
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
