(() => {
  const link = document.getElementById('referral-link');
  const copy = document.querySelector('[data-ref-copy]');
  const status = document.querySelector('[data-ref-copy-status]');
  if (link && copy && status) {
    copy.hidden = false;
    copy.addEventListener('click', async () => {
      try {
        if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(link.value);
        status.textContent = 'Your referral link was copied. Disclose your commission when sharing.';
      } catch (error) {
        link.focus(); link.select();
        status.textContent = 'Your link is selected. Use your device’s Copy command to copy it.';
      }
    });
  }
  document.querySelectorAll('[data-ref-copy-target]').forEach((button) => {
    const target = document.getElementById(button.dataset.refCopyTarget);
    const message = button.parentElement?.nextElementSibling;
    if (!target) return;
    button.addEventListener('click', async () => {
      try {
        if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(target.value);
        if (message) message.textContent = 'Fan Scout link copied. Add the talent name before sharing.';
      } catch (error) {
        target.focus(); target.select();
        if (message) message.textContent = 'Link selected. Use your device’s Copy command.';
      }
    });
  });
  const count = document.getElementById('ref-count');
  const spend = document.getElementById('ref-spend');
  const estimate = document.getElementById('ref-estimate');
  if (count && spend && estimate) {
    const render = () => {
      const creators = Number(count.value), purchase = Number(spend.value);
      if (!Number.isFinite(creators) || !Number.isInteger(creators) || creators < 0 || creators > 10000 ||
          !Number.isFinite(purchase) || purchase < 0 || purchase > 100000000) {
        estimate.textContent = 'Enter valid amounts'; return;
      }
      estimate.textContent = new Intl.NumberFormat('en-NG', {style: 'currency', currency: 'NGN', minimumFractionDigits: 2}).format(creators * purchase * 0.25);
    };
    count.addEventListener('input', render); spend.addEventListener('input', render); render();
  }
})();
