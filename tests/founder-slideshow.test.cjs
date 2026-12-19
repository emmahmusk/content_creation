const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../static/js/founder-slideshow.js'), 'utf8');

function setup({ widths = [960, 810, 960], reduced = false } = {}) {
  const node = () => ({
    handlers: {}, attrs: {}, classes: {},
    addEventListener(name, fn) { this.handlers[name] = fn; },
    setAttribute(name, value) { this.attrs[name] = value; },
    get classList() { return { toggle: (name, value) => { this.classes[name] = value; } }; }
  });
  const slides = widths.map(width => ({ ...node(), complete: width !== null, naturalWidth: width || 0 }));
  const dots = widths.map(node);
  dots.forEach(dot => {
    dot.querySelector = () => ({
      animate(frames, duration) {
        dot.progress = {duration, cancelled: false};
        return {cancel: () => { dot.progress.cancelled = true; }};
      }
    });
  });
  const toggle = node(), controls = node(), gallery = node(), document = node();
  const motion = { ...node(), matches: reduced };
  gallery.querySelectorAll = selector => selector === '.founder-slide' ? slides : dots;
  gallery.querySelector = selector => selector === '.founder-slide-toggle' ? toggle : controls;
  document.querySelector = selector => selector === '[data-founder-slideshow]' ? gallery : null;
  let tick, visibility;
  vm.runInNewContext(script, {
    document, matchMedia: () => motion,
    IntersectionObserver: class {
      constructor(fn) { visibility = ratio => fn([{intersectionRatio: ratio}]); }
      observe() {}
    },
    setInterval(fn, ms) {
      assert.equal(ms, 3000);
      assert.equal(tick, undefined);
      tick = fn;
      return fn;
    },
    clearInterval(id) { if (id === tick) tick = undefined; }
  });
  return { slides, dots, toggle, controls, gallery, document, visibility, motion, get tick() { return tick; } };
}

test('alternates between the two seated portraits every three seconds', () => {
  const c = setup({widths: [960, 960]});
  for (const active of [1, 0, 1, 0]) {
    c.tick();
    c.slides.forEach((slide, i) => {
      assert.equal(slide.classes['is-active'], i === active);
      assert.equal(slide.attrs['aria-hidden'], String(i !== active));
      assert.equal(c.dots[i].attrs['aria-pressed'], String(i === active));
    });
  }
});

test('progress follows the active portrait and stops on pause or manual selection', () => {
  const c = setup();
  assert.equal(c.dots[0].progress.duration, 3000);
  c.tick();
  assert.equal(c.dots[1].progress.duration, 3000);
  c.dots[2].handlers.click();
  assert.equal(c.dots[1].progress.cancelled, true);
  assert.equal(c.dots[2].progress.duration, 3000);
  c.toggle.handlers.click();
  assert.equal(c.dots[2].progress.cancelled, true);
  c.toggle.handlers.click();
  assert.equal(c.dots[2].progress.cancelled, false);
});

test('pause survives manual selection and returning to the page until play is clicked', () => {
  const c = setup();
  c.toggle.handlers.click();
  assert.equal(c.toggle.attrs['aria-label'], 'Play photo slideshow');
  c.dots[1].handlers.click();
  c.visibility(0);
  c.visibility(1);
  assert.equal(c.tick, undefined);
  c.toggle.handlers.click();
  c.tick();
  assert.equal(c.slides[2].classes['is-active'], true);
  c.document.hidden = true;
  c.document.handlers.visibilitychange();
  assert.equal(c.tick, undefined);
});

test('reduced motion starts paused and offscreen portraits stop advancing', () => {
  const c = setup({reduced: true});
  assert.equal(c.tick, undefined);
  c.toggle.handlers.click();
  assert.equal(c.dots[0].progress, undefined);
  c.visibility(0);
  assert.equal(c.tick, undefined);
  c.visibility(1);
  c.tick();
  c.motion.handlers.change();
  assert.equal(c.tick, undefined);
});

test('failed photos are skipped and late photos join when ready', () => {
  const c = setup({widths: [0, 810, null]});
  assert.equal(c.slides[1].classes['is-active'], true);
  assert.equal(c.controls.hidden, true);
  assert.equal(c.tick, undefined);
  Object.assign(c.slides[2], {complete: true, naturalWidth: 960});
  c.slides[2].handlers.load();
  assert.equal(c.controls.hidden, false);
  assert.equal(c.dots[0].disabled, true);
  c.tick();
  assert.equal(c.slides[2].classes['is-active'], true);
  c.tick();
  assert.equal(c.slides[1].classes['is-active'], true);
  assert.equal(setup({widths: [0, 0, 0]}).gallery.classes['is-unavailable'], true);
});
