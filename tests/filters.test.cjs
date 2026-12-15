'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {apply, checkDimensions, inspectFile, maxBytes} = require('../gallery/filters.js');

function image(width, height, pixel) {
  const pixels = new Uint8ClampedArray(width * height * 4);
  for (let i = 0; i < width * height; i++) pixels.set(pixel(i), i * 4);
  return {width, height, pixels};
}
function mono(values, width = values.length) {
  return image(width, values.length / width, i => [values[i], values[i], values[i], 255]);
}
const red = out => Array.from(out.pixels.filter((_, i) => i % 4 === 0));

test('reject fake formats, oversized inputs, and expanded results before rendering', () => {
  assert.throws(() => inspectFile(new TextEncoder().encode('<svg/>').buffer));
  assert.throws(() => inspectFile(new ArrayBuffer(maxBytes + 1)), /20 MiB/);
  assert.throws(() => checkDimensions(8193, 1), /large/);
  assert.throws(() => checkDimensions(4096, 3073), /large/);
  assert.throws(() => apply(mono([1, 2]), {tool: 'unknown'}), /operation/);
  assert.throws(() => apply({width: 2, height: 1, pixels: []}, {tool: 'rotate'}), /RGBA/);
  const file = new Uint8Array(33);
  file.set([137,80,78,71,13,10,26,10,0,0,0,13,73,72,68,82]);
  const view = new DataView(file.buffer);
  view.setUint32(16, 9000); view.setUint32(20, 1);
  assert.throws(() => inspectFile(file.buffer), /large/);
  const horizontal = image(8192, 1, () => [9, 8, 7, 255]);
  assert.throws(() => apply(horizontal, {tool: 'rotate', angle: 45, expand: true, interpolation: 'nearest'}), /large/);
});

test('mean/luminance are different and non-geometric tools preserve alpha and input', () => {
  const source = image(3, 2, i => [255, 0, 0, i * 51]);
  const original = source.pixels.slice();
  for (const [mode, value] of [['mean', 85], ['luma', 76]]) {
    const result = apply(source, {tool: 'grayscale', mode});
    assert.deepEqual(red(result), new Array(6).fill(value));
    for (let i = 0; i < 6; i++) assert.equal(result.pixels[i * 4 + 3], i * 51);
  }
  assert.deepEqual(source.pixels, original);
});

test('ordered dithering reproduces thresholds at every 8-bit intensity', () => {
  const source = mono(Array.from({length: 256 * 16}, (_, n) => n >> 4), 4);
  const binary = [[0,128,32,160],[192,64,224,96],[48,176,16,144],[240,112,208,80]];
  const four = [[0,56],[84,28]];
  for (const [levels, matrix] of [[2, binary], [4, four]]) {
    const result = red(apply(source, {tool: 'dither', levels}));
    const step = 255 / (levels - 1);
    for (let i = 0; i < result.length; i++) {
      const threshold = matrix[Math.floor(i / 4) % matrix.length][i % matrix.length];
      const original = i >> 4;
      const expected = original - original % step + (original % step > threshold ? step : 0);
      assert.equal(result[i], expected);
    }
  }
});

test('equalization spreads a ramp, preserves a constant and respects zero strength', () => {
  const source = mono([20, 40, 60, 80]);
  assert.deepEqual(red(apply(source, {tool: 'equalize', strength: 100})), [0, 85, 170, 255]);
  assert.deepEqual(apply(source, {tool: 'equalize', strength: 0}), source);
  const flat = mono([23, 23, 23]);
  assert.deepEqual(apply(flat, {tool: 'equalize', strength: 100}), flat);
});

test('sliding mean and two-level median agree with a direct replicated-edge window', () => {
  const w = 11, h = 7;
  const source = image(w, h, i => [37 * i % 256, 79 * i % 256, i * i % 256, 253]);
  const clamp = (x, max) => Math.max(0, Math.min(x, max));
  for (const filter of ['average', 'median']) for (const kernel of [3, 5, 7, 9]) {
    const radius = kernel >> 1;
    const expected = source.pixels.slice();
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) {
      const entries = [];
      for (let dy = -radius; dy <= radius; dy++) for (let dx = -radius; dx <= radius; dx++) {
        const row = clamp(y + dy, h - 1), col = clamp(x + dx, w - 1);
        entries.push(source.pixels[(row * w + col) * 4 + c]);
      }
      expected[(y * w + x) * 4 + c] = filter === 'median'
        ? entries.sort((a, b) => a - b)[entries.length >> 1]
        : entries.reduce((a, b) => a + b, 0) / entries.length;
    }
    assert.deepEqual(apply(source, {tool: 'denoise', filter, kernel}).pixels, expected);
    assert.deepEqual(apply(source, {tool: 'sharpen', filter, kernel, amount: 0}), source);
  }
  const impulse = mono([30, 30, 30, 30, 220, 30, 30, 30, 30], 3);
  assert.equal(red(apply(impulse, {tool: 'sharpen', kernel: 3, filter: 'median', amount: 2}))[4], 255);
});

test('right-angle rotation handles mixed dimensions, opaque and transparent edges', () => {
  const source = mono([1, 2, 3, 4, 5, 6], 3);
  for (const interpolation of ['nearest', 'bilinear']) {
    const options = {tool: 'rotate', angle: 90, interpolation, expand: true};
    assert.deepEqual(apply(source, options), mono([3, 6, 2, 5, 1, 4], 2));
    assert.deepEqual(apply(source, {...options, angle: 0}), source);
  }
  const alpha = image(2, 1, i => i ? [255, 0, 0, 0] : [0, 255, 0, 255]);
  const rotated = apply(alpha, {tool: 'rotate', angle: 30, interpolation: 'bilinear', expand: true});
  for (let i = 0; i < rotated.pixels.length; i += 4) {
    if (rotated.pixels[i + 3]) assert.deepEqual([...rotated.pixels.slice(i, i + 3)], [0, 255, 0]);
  }
});

test('seeded noise repeats, is bounded and respects zero sigma', () => {
  const source = image(128, 128, () => [128, 128, 128, 255]);
  const options = {tool: 'noise', seed: 7, sigma: 12};
  const a = apply(source, options);
  assert.deepEqual(a, apply(source, options));
  assert.notDeepEqual(a, apply(source, {...options, seed: 8}));
  assert.deepEqual(source, apply(source, {...options, sigma: 0}));
  assert.throws(() => apply(source, {...options, seed: -1}), /Seed/);
  const redValues = red(a);
  const mean = redValues.reduce((a, b) => a + b) / redValues.length;
  const variance = redValues.reduce((a, b) => a + (b - mean) ** 2, 0) / redValues.length;
  assert.ok(Math.abs(mean - 128) < 0.3 && Math.abs(Math.sqrt(variance) - 12) < 0.3);
});

test('ASCII integrates partial cells, composites alpha and keeps final spaces', () => {
  const {asciiArt} = require('../gallery/filters.js');
  const source = image(4, 1, i => [
    [0, 0, 0, 255], [255, 255, 255, 255], [0, 0, 0, 128], [255, 255, 255, 0]
  ][i]);
  const original = source.pixels.slice();
  const options = {columns: 4, rows: 1, ramp: ' #'};
  assert.equal(asciiArt(source, options).text, '# # ');
  assert.equal(asciiArt(source, {...options, background: 'black'}).text, ' #  ');
  assert.equal(asciiArt(source, {...options, invert: true}).text, ' # #');
  assert.deepEqual(source.pixels, original);
  assert.equal(asciiArt(mono([0, 255]), {columns: 3, rows: 1, ramp: ' .#'}).text, '#. ');
  const flat = mono([128]);
  assert.equal(asciiArt(flat, {...options, rows: 4, bayer: true}).text, '# # \n # #\n# # \n # #');
  assert.equal(asciiArt(flat, {...options, rows: 4}).text, '    \n    \n    \n    ');
});

test('ASCII dimensions are independent and bounded with optional cell aspect correction', () => {
  const {asciiArt} = require('../gallery/filters.js');
  const source = mono([0, 127, 255, 255, 127, 0], 3);
  assert.equal(asciiArt(source, {columns: 9, ramp: ' .@'}).rows, 3);
  for (const [columns, rows] of [[1, 1], [512, 1], [2, 511], [37, 19], [512, 512]]) {
    const result = asciiArt(source, {columns, rows, ramp: ' .@'});
    assert.equal(result.text.length, (columns + 1) * rows - 1);
    assert.equal(result.text.split('\n').length, rows);
    assert.ok(result.text.split('\n').every(line => line.length === columns));
  }
  for (const invalid of [{columns: 513}, {columns: 0}, {rows: 0}, {rows: 3.5}, {rows: 513},
                         {ramp: ' '}, {ramp: '##'}, {ramp: 'ab\n'}, {ramp: ' .漢'}, {background: 'gray'}]) {
    assert.throws(() => asciiArt(source, {columns: 10, ramp: ' @', ...invalid}));
  }
  assert.throws(() => asciiArt(mono([0,0,0], 1), {columns: 512, ramp: ' @'}), /Auto rows/);
});
