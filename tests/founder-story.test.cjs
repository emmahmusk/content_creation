const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../static/js/founder-story.js'), 'utf8');

function setup({loaded = true, reduced = false} = {}) {
  const state = {observing: false, classes: []};
  const image = {
    complete: loaded, naturalWidth: loaded ? 960 : 0,
    addEventListener(event, fn) { state[event] = fn; }
  };
  const figure = {querySelector: () => image, classList: {add: name => state.classes.push(name)}};
  class IntersectionObserver {
    constructor(callback) { state.scroll = intersectionRatio => callback([{intersectionRatio}]); }
    observe(target) { assert.equal(target, figure); state.observing = true; }
    disconnect() { state.observing = false; }
  }
  vm.runInNewContext(script, {
    window: {IntersectionObserver}, IntersectionObserver,
    document: {querySelector: () => figure}, matchMedia: () => ({matches: reduced})
  });
  return state;
}

test('the light waits for the chapter illustration and runs only once in view', () => {
  const state = setup({loaded: false});
  assert.equal(state.observing, false);
  state.load();
  assert.equal(state.observing, true);
  state.scroll(0.2);
  assert.deepEqual(state.classes, []);
  state.scroll(0.5);
  assert.deepEqual(state.classes, ['is-lit']);
  assert.equal(state.observing, false);
});

test('cached artwork is observed immediately unless reduced motion is enabled', () => {
  assert.equal(setup().observing, true);
  assert.equal(setup({reduced: true}).observing, false);
});
