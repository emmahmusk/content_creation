const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../static/js/referrals.js'), 'utf8');

function setup({clipboard = true, denied = false} = {}) {
  const state = {copied: '', selected: false};
  const field = value => ({value, handlers: {}, addEventListener(name, handler) { this.handlers[name] = handler; }});
  const count = field('4'), spend = field('35000'), output = {textContent: ''};
  const link = field('https://kraftaa.com/referrals/invite/personal-code/');
  link.focus = () => {}; link.select = () => { state.selected = true; };
  const copy = field(''); copy.hidden = true;
  const status = {textContent: ''};
  vm.runInNewContext(script, {Intl, Number,
    document: {getElementById(id) { return {'ref-count': count, 'ref-spend': spend, 'ref-estimate': output, 'referral-link': link}[id]; },
      querySelector(selector) { return selector === '[data-ref-copy]' ? copy : status; },
      querySelectorAll() { return []; }},
    navigator: {clipboard: clipboard ? {async writeText(value) { if (denied) throw new Error('Denied'); state.copied = value; }} : undefined}});
  return {state, count, spend, output, link, copy, status};
}

test('illustrative calculator uses 25 percent and updates without creating earnings', () => {
  const c = setup(); assert.match(c.output.textContent, /35,000\.00/);
  c.count.value = '10'; c.count.handlers.input(); assert.match(c.output.textContent, /87,500\.00/);
  c.spend.value = '0'; c.spend.handlers.input(); assert.match(c.output.textContent, /0\.00/);
});
test('calculator rejects negative fractional nonfinite and excessive inputs', () => {
  for (const value of ['-1', '1.2', 'Infinity', '10001', 'nonsense']) {
    const c = setup(); c.count.value = value; c.count.handlers.input(); assert.match(c.output.textContent, /valid amounts/);
  }
});
test('copy button copies only the personal invitation and confirms disclosure', async () => {
  const c = setup(); assert.equal(c.copy.hidden, false); await c.copy.handlers.click();
  assert.equal(c.state.copied, c.link.value); assert.match(c.status.textContent, /Disclose/);
});
test('clipboard fallback selects the link when unavailable or denied', async () => {
  for (const options of [{clipboard: false}, {denied: true}]) {
    const c = setup(options); await c.copy.handlers.click(); assert.equal(c.state.selected, true); assert.match(c.status.textContent, /Copy command/);
  }
});
