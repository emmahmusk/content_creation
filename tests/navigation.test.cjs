const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../static/js/navigation.js'), 'utf8');

function setup() {
  const node = () => ({handlers: {}, attrs: {}, focused: false,
    addEventListener(name, fn) {this.handlers[name] = fn;}, setAttribute(name, value) {this.attrs[name] = value;}, focus() {this.focused = true;}});
  const summaryA = node(), summaryB = node();
  const a = {...node(), open: false, querySelector: () => summaryA};
  const b = {...node(), open: false, querySelector: () => summaryB};
  const toggle = node(), themeTrigger = node(), link = node();
  const classes = new Set(['nav-open']);
  const body = {classList: {contains: name => classes.has(name), remove: name => classes.delete(name)}};
  const themeClasses = new Set(['is-open']);
  const theme = {classList: {remove: name => themeClasses.delete(name)}};
  const root = {querySelectorAll(selector) {return selector === '[data-nav-dropdown]' ? [a,b] : [link];},
    querySelector(selector) {return {'.nav-toggle': toggle, '.theme-trigger': themeTrigger, '.theme-control': theme}[selector];},
    contains(target) {return target?.inside === true;}};
  const document = {...node(), body, querySelector: () => root};
  const media = node(), window = {...node(), matchMedia: () => media};
  vm.runInNewContext(script, {document, window});
  return {a,b,toggle,themeTrigger,themeClasses,link,classes,document,window,media,summaryA};
}

test('opening one native menu closes other menus and the appearance popup', () => {
  const c = setup(); c.b.open = true; c.a.open = true; c.a.handlers.toggle();
  assert.equal(c.b.open, false); assert.equal(c.a.open, true);
  assert.equal(c.themeClasses.has('is-open'), false); assert.equal(c.themeTrigger.attrs['aria-expanded'], 'false');
});
test('outside clicks close menus while internal clicks preserve the current menu', () => {
  const c = setup(); c.a.open = true; c.document.handlers.click({target: {inside: true}}); assert.equal(c.a.open, true);
  c.document.handlers.click({target: {inside: false}}); assert.equal(c.a.open, false);
});
test('Escape closes the active menu and returns focus to its summary', () => {
  const c = setup(); c.a.open = true; c.document.handlers.keydown({key: 'Escape'});
  assert.equal(c.a.open, false); assert.equal(c.summaryA.focused, true);
});
test('Escape closes mobile navigation and restores toggle accessibility', () => {
  const c = setup(); c.document.handlers.keydown({key: 'Escape'});
  assert.equal(c.classes.has('nav-open'), false); assert.equal(c.toggle.attrs['aria-expanded'], 'false');
  assert.equal(c.toggle.attrs['aria-label'], 'Open menu'); assert.equal(c.toggle.focused, true);
});
test('following a link closes menus and removes mobile scroll locking', () => {
  const c = setup(); c.a.open = true; c.link.handlers.click();
  assert.equal(c.a.open, false); assert.equal(c.classes.has('nav-open'), false);
});
test('returning to desktop and browser history restore clean menu state', () => {
  const c = setup(); c.a.open = true; c.media.handlers.change({matches: true});
  assert.equal(c.a.open, false); assert.equal(c.classes.has('nav-open'), false);
  c.b.open = true; c.window.handlers.pageshow(); assert.equal(c.b.open, false);
});
test('appearance trigger closes other menus and pages without this navigation are unaffected', () => {
  const c = setup(); c.a.open = true; c.themeTrigger.handlers.click(); assert.equal(c.a.open, false);
  assert.doesNotThrow(() => vm.runInNewContext(script, {document: {querySelector: () => null}}));
});
