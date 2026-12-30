(() => {
  document.querySelectorAll('.clash-portrait img').forEach((image) => {
    image.addEventListener('error', () => image.remove());
  });

  const shell = document.querySelector('.clash-shell');
  const status = document.querySelector('#clash-choice');
  if (!shell) return;

  const brandImage = () => new Promise((resolve) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => resolve(null);
    image.src = shell.dataset.wordmark || '';
  });

  const wrap = (ctx, text, x, y, width, lineHeight, maxLines = 2) => {
    const words = String(text || '').split(/\s+/);
    let line = '';
    let lines = [];
    words.forEach((word) => {
      const next = line ? `${line} ${word}` : word;
      if (ctx.measureText(next).width > width && line) {
        lines.push(line);
        line = word;
      } else {
        line = next;
      }
    });
    if (line) lines.push(line);
    if (lines.length > maxLines) {
      lines = lines.slice(0, maxLines);
      let last = lines[maxLines - 1];
      while (last && ctx.measureText(`${last}…`).width > width) last = last.slice(0, -1);
      lines[maxLines - 1] = `${last.trim()}…`;
    }
    lines.forEach((value, index) => ctx.fillText(value, x, y + index * lineHeight));
    return lines.length;
  };

  const makeCard = async (button) => {
    const data = button.dataset;
    const canvas = document.createElement('canvas');
    canvas.width = 1080;
    canvas.height = 1350;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Image export is unavailable in this browser.');

    const accent = getComputedStyle(shell).getPropertyValue('--accent').trim() || '#e88c61';
    const glow = ctx.createRadialGradient(820, 280, 30, 820, 280, 700);
    glow.addColorStop(0, accent);
    glow.addColorStop(1, 'transparent');
    ctx.fillStyle = '#0b0d12';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.save();
    ctx.globalAlpha = 0.2;
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.restore();
    ctx.strokeStyle = '#ffffff24';
    ctx.lineWidth = 2;
    ctx.strokeRect(36, 36, canvas.width - 72, canvas.height - 72);
    ctx.fillStyle = accent;
    ctx.fillRect(36, 36, canvas.width - 72, 7);

    const logo = await brandImage();
    if (logo) ctx.drawImage(logo, 76, 82, 250, 56);
    ctx.fillStyle = '#a8abb6';
    ctx.font = '700 17px Arial, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText('COLLAB CLASH  ·  KRAFTAA', 1004, 116);

    ctx.textAlign = 'left';
    ctx.fillStyle = accent;
    ctx.font = '800 18px Arial, sans-serif';
    ctx.fillText('THE COMMUNITY PICK', 80, 228);
    ctx.fillStyle = '#f7f7f8';
    ctx.font = '800 68px Arial, sans-serif';
    const titleLines = wrap(ctx, data.title, 80, 330, 850, 82, 2);
    const titleBottom = 330 + Math.max(1, titleLines) * 82;
    ctx.fillStyle = '#aeb0bc';
    ctx.font = '500 27px Arial, sans-serif';
    const artistLines = wrap(ctx, data.artists, 82, titleBottom + 8, 840, 38, 2);

    const metricsTop = titleBottom + Math.max(1, artistLines) * 38 + 82;
    ctx.strokeStyle = '#ffffff25';
    ctx.beginPath();
    ctx.moveTo(80, metricsTop - 48);
    ctx.lineTo(1000, metricsTop - 48);
    ctx.stroke();

    const rank = Number(data.rank || 0);
    const votes = Number(data.votes || 0);
    const totalVotes = Number(data.totalVotes || 0);
    const share = data.share ? `${data.share}%` : `${votes} / ${totalVotes} picks`;
    ctx.fillStyle = '#8f929f';
    ctx.font = '800 16px Arial, sans-serif';
    ctx.fillText('CURRENT RANK', 82, metricsTop);
    ctx.fillText('POLL SHARE', 560, metricsTop);
    ctx.fillStyle = '#f7f7f8';
    ctx.font = '800 78px Arial, sans-serif';
    ctx.fillText(rank ? `#${String(rank).padStart(2, '0')}` : 'N/A', 80, metricsTop + 91);
    ctx.font = '800 47px Arial, sans-serif';
    ctx.fillText(share, 558, metricsTop + 88);

    const evidenceTop = metricsTop + 178;
    ctx.fillStyle = '#171a22';
    ctx.fillRect(80, evidenceTop, 920, 190);
    ctx.strokeStyle = `${accent}88`;
    ctx.strokeRect(80, evidenceTop, 920, 190);
    ctx.fillStyle = accent;
    ctx.font = '800 16px Arial, sans-serif';
    ctx.fillText('THE CREDIT RECORD', 108, evidenceTop + 42);
    ctx.fillStyle = '#f7f7f8';
    ctx.font = '700 32px Arial, sans-serif';
    const evidenceLines = wrap(ctx, `${data.sharedTitles || 0} documented title${Number(data.sharedTitles) === 1 ? '' : 's'} with ${data.partner || 'this collaborator'} ${data.scope || 'in this file'}`, 108, evidenceTop + 98, 850, 40, 2);
    ctx.fillStyle = '#9da0ad';
    ctx.font = '500 16px Arial, sans-serif';
    ctx.fillText('Credits documented in this artist file · not a streaming or popularity count', 108, evidenceTop + 154 + (evidenceLines > 1 ? 30 : 0));

    const promptY = evidenceTop + 264;
    ctx.fillStyle = '#f7f7f8';
    ctx.font = '700 28px Arial, sans-serif';
    ctx.fillText('Is this your Current favorite?', 82, promptY);
    ctx.fillStyle = '#9da0ad';
    ctx.font = '500 17px Arial, sans-serif';
    ctx.fillText(`MusicBrainz credit checked ${data.checked || 'recently'} · member picks update as people take part`, 82, promptY + 42);

    if (logo) {
      ctx.save();
      ctx.globalAlpha = 0.28;
      ctx.drawImage(logo, 744, 1160, 250, 56);
      ctx.restore();
    }
    ctx.fillStyle = '#777b88';
    ctx.font = '700 14px Arial, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('KRAFTAA  ·  AN UNOFFICIAL COMMUNITY RESEARCH EXPERIMENT', 80, 1211);
    ctx.fillStyle = '#676b77';
    ctx.font = '500 13px Arial, sans-serif';
    ctx.fillText('One Current favorite per Kraftaa account. MusicBrainz coverage can be incomplete.', 80, 1241);
    const shareUrl = String(data.shareUrl || '').replace(/^https?:\/\//, '');
    ctx.fillStyle = accent;
    ctx.font = '700 14px Arial, sans-serif';
    ctx.fillText(shareUrl, 80, 1274, 900);
    return canvas;
  };

  const save = (canvas, title) => new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (!blob) return reject(new Error('Could not create the share image.'));
      const safeTitle = String(title || 'collab-verdict').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 48);
      const filename = `kraftaa-${safeTitle || 'collab-verdict'}.png`;
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      resolve({blob, filename});
    }, 'image/png');
  });

  document.querySelectorAll('[data-share-card]').forEach((button) => {
    button.addEventListener('click', async () => {
      button.disabled = true;
      try {
        const canvas = await makeCard(button);
        await save(canvas, button.dataset.title);
        if (status) status.textContent = 'Your Kraftaa share card is ready to post.';
      } catch (error) {
        if (status) status.textContent = error.message || 'Could not create the share card.';
      } finally {
        button.disabled = false;
      }
    });
  });

  document.querySelectorAll('[data-share-native]').forEach((button) => {
    button.addEventListener('click', async () => {
      const cardButton = button.closest('.clash-ballot-card')?.querySelector('[data-share-card]');
      if (!cardButton) return;
      button.disabled = true;
      try {
        const canvas = await makeCard(cardButton);
        const {blob, filename} = await new Promise((resolve, reject) => {
          canvas.toBlob((value) => value ? resolve({blob: value, filename: `kraftaa-${String(cardButton.dataset.title || 'collab-verdict').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 48)}.png`}) : reject(new Error('Could not create the share image.')), 'image/png');
        });
        const file = new File([blob], filename, {type: 'image/png'});
        if (navigator.share && navigator.canShare?.({files: [file]})) {
          await navigator.share({files: [file], title: `${cardButton.dataset.artists}: ${cardButton.dataset.title}`, text: 'This is my Current favorite. What would you pick?', url: cardButton.dataset.shareUrl || window.location.href});
        } else {
          await save(canvas, cardButton.dataset.title);
          if (status) status.textContent = 'This browser cannot share image files directly. The card was downloaded so you can attach it to your post.';
        }
      } catch (error) {
        if (error.name !== 'AbortError' && status) status.textContent = error.message || 'Could not open sharing on this device.';
      } finally {
        button.disabled = false;
      }
    });
  });

  document.querySelectorAll('[data-copy-fan-link]').forEach((button) => {
    button.addEventListener('click', async () => {
      const input = button.closest('.clash-captain-link-row')?.querySelector('[data-fan-link]');
      if (!input) return;
      try {
        await navigator.clipboard.writeText(input.value);
        button.textContent = 'Copied';
        if (status) status.textContent = 'Your Fan Captain link has been copied.';
      } catch (_error) {
        input.focus();
        input.select();
        button.textContent = 'Select and copy';
        if (status) status.textContent = 'Select the link and copy it to share your campaign.';
      }
      window.setTimeout(() => { button.textContent = 'Copy link'; }, 2200);
    });
  });
})();
