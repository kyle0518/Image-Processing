'use strict';

// One implementation, usable inside a worker, the header preflight, and Node tests.
// Pixels are 8-bit *unpremultiplied* RGBA in browser display space.
const ImageFilters = (() => {
  const maxBytes = 20 * 1024 * 1024;
  const maxPixels = 4096 * 3072;
  const maxSide = 8192;
  const clamp = (value, end) => Math.max(0, Math.min(value, end));
  const gray = (p, i) => Math.round((299 * p[i] + 587 * p[i + 1] + 114 * p[i + 2]) / 1000);

  function checkDimensions(width, height) {
    if (!Number.isInteger(width) || !Number.isInteger(height) || width <= 0 || height <= 0) {
      throw Error('Invalid image dimensions.');
    }
    if (width > maxSide || height > maxSide || width * height > maxPixels) {
      throw Error('Image too large. Use at most 12,582,912 pixels and 8,192 px per side, or turn off Expand.');
    }
    return {width, height};
  }

  // Check dimensions before asking the browser to decode an oversized file.
  // File extensions and supplied MIME type alone cannot identify raster data.
  function inspectFile(buffer) {
    if (!buffer.byteLength || buffer.byteLength > maxBytes) throw Error('Choose a nonempty file up to 20 MiB.');
    const view = new DataView(buffer);
    const bytes = new Uint8Array(buffer);
    const tag = offset => String.fromCharCode(...bytes.subarray(offset, offset + 4));
    if (bytes.length >= 33 && view.getUint32(0) === 0x89504e47 && view.getUint32(4) === 0x0d0a1a0a
        && view.getUint32(8) === 13 && tag(12) === 'IHDR') {
      const size = checkDimensions(view.getUint32(16), view.getUint32(20));
      for (let at = 8; at + 12 <= bytes.length; at += 12 + view.getUint32(at)) {
        if (tag(at + 4) === 'acTL') throw Error('Animated images are not supported.');
        if (tag(at + 4) === 'IDAT') break;
      }
      return {...size, type: 'image/png'};
    }
    if (bytes[0] === 255 && bytes[1] === 216) {
      const frame = [192, 193, 194, 195, 197, 198, 199, 201, 202, 203, 205, 206, 207];
      for (let at = 2; at + 4 < bytes.length;) {
        if (bytes[at++] !== 255) break;
        while (bytes[at] === 255) at++;
        const marker = bytes[at++];
        if (marker === 218 || marker === 217 || at + 2 > bytes.length) break;
        const length = view.getUint16(at);
        if (length < 2 || at + length > bytes.length) break;
        if (frame.includes(marker) && length >= 8) {
          return {...checkDimensions(view.getUint16(at + 5), view.getUint16(at + 3)), type: 'image/jpeg'};
        }
        at += length;
      }
    }
    if (bytes.length >= 30 && tag(0) === 'RIFF' && tag(8) === 'WEBP') {
      const codec = tag(12);
      let width, height;
      if (codec === 'VP8X') {
        if (bytes[20] & 2) throw Error('Animated images are not supported.');
        width = (view.getUint32(24, true) & 0xffffff) + 1;
        height = (view.getUint32(26, true) >>> 8) + 1;
      } else if (codec === 'VP8L' && bytes[20] === 0x2f) {
        const bits = view.getUint32(21, true);
        width = (bits & 0x3fff) + 1;
        height = ((bits >>> 14) & 0x3fff) + 1;
      } else if (codec === 'VP8 ' && bytes[23] === 0x9d && bytes[24] === 1 && bytes[25] === 0x2a) {
        width = view.getUint16(26, true) & 0x3fff;
        height = view.getUint16(28, true) & 0x3fff;
      }
      if (width && height) return {...checkDimensions(width, height), type: 'image/webp'};
    }
    throw Error('Choose a valid, nonanimated PNG, JPEG or WebP image.');
  }

  function validate(value, low, high, label, integer = false) {
    if (!Number.isFinite(value) || value < low || value > high || (integer && !Number.isInteger(value))) {
      throw Error(label + ' must be ' + (integer ? 'a whole number ' : '') + 'between ' + low + ' and ' + high + '.');
    }
  }

  function contrastMap(pixels) {
    const hist = new Uint32Array(256);
    let count = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (!pixels[i + 3]) continue;
      hist[gray(pixels, i)]++;
      count++;
    }
    const first = hist.find(n => n > 0);
    const ratio = new Float64Array(256);
    let total = 0;
    for (let v = 0; v < 256; v++) {
      total += hist[v];
      ratio[v] = v && first && first !== count ? Math.max(0, total - first) * 255 / (count - first) / v : 1;
    }
    return ratio;
  }

  function normalGenerator(seed) {
    // Mulberry32 + Box–Muller. Repeatable here, not the NumPy random stream.
    const uniform = () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    let spare;
    return () => {
      if (spare !== undefined) {
        const value = spare;
        spare = undefined;
        return value;
      }
      const amplitude = Math.sqrt(-2 * Math.log1p(-uniform()));
      const phase = 2 * Math.PI * uniform();
      spare = amplitude * Math.sin(phase);
      return amplitude * Math.cos(phase);
    };
  }

  const binaryThresholds = [[0,128,32,160], [192,64,224,96], [48,176,16,144], [240,112,208,80]];

  function autoRows(width, height, columns) {
    // The preview uses monospace cells approximately twice as tall as wide.
    return Math.max(1, Math.round(height * columns / (2 * width)));
  }

  function asciiArt({width, height, pixels}, options) {
    checkDimensions(width, height);
    if (!(pixels instanceof Uint8ClampedArray) || pixels.length !== width * height * 4) {
      throw Error('Expected an 8-bit RGBA image.');
    }
    const {columns, ramp, background = 'white', invert = false, bayer = false} = options;
    validate(columns, 1, 512, 'Columns', true);
    const rows = options.rows ?? autoRows(width, height, columns);
    if (rows > 512 && options.rows == null) {
      throw Error('Auto rows exceeds 512. Reduce the columns or set rows manually.');
    }
    validate(rows, 1, 512, 'Rows', true);
    if (typeof ramp !== 'string' || !/^[ -~]{2,32}$/.test(ramp) || new Set(ramp).size < 2) {
      throw Error('Use 2–32 printable ASCII characters with at least two different symbols.');
    }
    if (!['white', 'black'].includes(background)) throw Error('Choose a white or black background.');

    // Integrate the area covered by each source pixel in the output cell. Integer
    // coordinates avoid resampling drift for non-integral ratios and tiny files.
    // Compositing uses dark ink on white, or light ink on black; transparent
    // pixels need no ink on either background. Never trim spaces from the ramp.
    const white = background === 'white';
    const full = 255 * 255 * width * height;
    const lines = [];
    for (let y = 0; y < rows; y++) {
      const top = y * height, bottom = top + height;
      const firstY = Math.floor(top / rows), lastY = Math.ceil(bottom / rows);
      let line = '';
      for (let x = 0; x < columns; x++) {
        const left = x * width, right = left + width;
        const firstX = Math.floor(left / columns), lastX = Math.ceil(right / columns);
        let ink = 0;
        for (let sy = firstY; sy < lastY; sy++) {
          const dy = Math.min(bottom, (sy + 1) * rows) - Math.max(top, sy * rows);
          let at = 4 * (sy * width + firstX);
          for (let sx = firstX; sx < lastX; sx++, at += 4) {
            const dx = Math.min(right, (sx + 1) * columns) - Math.max(left, sx * columns);
            const luminance = gray(pixels, at);
            ink += (white ? 255 - luminance : luminance) * pixels[at + 3] * dx * dy;
          }
        }
        const scaled = (invert ? full - ink : ink) * (ramp.length - 1);
        const threshold = bayer ? binaryThresholds[y % 4][x % 4] + 8 : 128;
        const level = Math.floor(scaled / full) + Number((scaled % full) * 256 >= threshold * full);
        line += ramp[level];
      }
      lines.push(line);
    }
    return {columns, rows, text: lines.join('\n')};
  }

  function perPixel({width, height, pixels}, options) {
    const {tool, levels, mode, strength, seed, sigma} = options;
    const thresholds = levels === 2
      ? binaryThresholds
      : [[0,56], [84,28]];
    if (tool === 'dither' && ![2, 4].includes(levels)) throw Error('Choose 2 or 4 gray levels.');
    if (tool === 'grayscale' && !['mean', 'luma'].includes(mode)) throw Error('Choose a grayscale method.');
    if (tool === 'equalize') validate(strength, 0, 100, 'Strength');
    if (tool === 'noise') {
      validate(sigma, 0, 80, 'Noise');
      validate(seed, 0, 4294967295, 'Seed', true);
    }
    const shift = tool === 'equalize' ? contrastMap(pixels) : null;
    const normal = normalGenerator(seed);
    const out = new Uint8ClampedArray(pixels.length);
    for (let y = 0, i = 0; y < height; y++) {
      const row = thresholds[y % thresholds.length];
      for (let x = 0; x < width; x++, i += 4) {
        const value = gray(pixels, i);
        out[i + 3] = pixels[i + 3];
        if (tool === 'grayscale') {
          out[i] = out[i + 1] = out[i + 2] = mode === 'mean'
            ? (pixels[i] + pixels[i + 1] + pixels[i + 2]) / 3 : value;
        } else if (tool === 'dither') {
          const step = levels === 2 ? 255 : 85;
          const level = Math.floor(value / step) + Number(value % step > row[x % row.length]);
          out[i] = out[i + 1] = out[i + 2] = level * step;
        } else if (tool === 'equalize') {
          const ratio = 1 + (shift[value] - 1) * strength / 100;
          for (let c = 0; c < 3; c++) out[i + c] = pixels[i + c] * ratio;
        } else {
          const noise = sigma * normal();
          for (let c = 0; c < 3; c++) out[i + c] = pixels[i + c] + noise;
        }
      }
    }
    return {width, height, pixels: out};
  }

  function filter({width, height, pixels}, options) {
    const {kernel, filter: method, tool, amount} = options;
    if (![3, 5, 7, 9].includes(kernel)) throw Error('Choose an odd kernel between 3 and 9.');
    if (!['average', 'median'].includes(method)) throw Error('Choose Average or Median.');
    if (tool === 'sharpen') validate(amount, 0, 4, 'Amount');
    const radius = kernel >> 1, area = kernel * kernel;
    const median = method === 'median';
    const bins = new Uint16Array(256), coarse = new Uint16Array(16);
    const rowOffsets = new Int32Array(kernel);
    const out = pixels.slice();
    // Slide a window across each row. For a median, search 16 coarse buckets,
    // then at most 16 fine values rather than allocating and sorting per pixel.
    for (let y = 0; y < height; y++) {
      for (let k = 0; k < kernel; k++) rowOffsets[k] = 4 * width * clamp(y + k - radius, height - 1);
      for (let c = 0; c < 3; c++) {
        let sum = 0;
        if (median) { bins.fill(0); coarse.fill(0); }
        for (let k = 0; k < kernel; k++) {
          for (let x = -radius; x <= radius; x++) {
            const v = pixels[rowOffsets[k] + clamp(x, width - 1) * 4 + c];
            if (median) { bins[v]++; coarse[v >> 4]++; }
            else sum += v;
          }
        }
        for (let x = 0; x < width; x++) {
          let smooth;
          if (median) {
            let remaining = area >> 1, bucket = 0;
            while (remaining >= coarse[bucket]) remaining -= coarse[bucket++];
            let value = bucket << 4;
            while (remaining >= bins[value]) remaining -= bins[value++];
            smooth = value;
          } else smooth = sum / area;
          const at = (y * width + x) * 4 + c;
          out[at] = tool === 'denoise' ? smooth : pixels[at] + amount * (pixels[at] - smooth);
          const leaving = Math.max(0, x - radius) * 4 + c;
          const arriving = Math.min(width - 1, x + radius + 1) * 4 + c;
          for (let k = 0; k < kernel; k++) {
            const add = pixels[rowOffsets[k] + arriving], remove = pixels[rowOffsets[k] + leaving];
            if (median) {
              bins[add]++; coarse[add >> 4]++;
              bins[remove]--; coarse[remove >> 4]--;
            } else sum += add - remove;
          }
        }
      }
    }
    return {width, height, pixels: out};
  }

  function rotate({width: w, height: h, pixels}, {angle, expand, interpolation}) {
    validate(angle, -180, 180, 'Angle');
    if (!['nearest', 'bilinear'].includes(interpolation)) throw Error('Unknown interpolation.');
    const radians = angle * Math.PI / 180;
    const cos = Math.cos(radians), sin = Math.sin(radians);
    const extent = (a, b) => Math.ceil(a * Math.abs(cos) + b * Math.abs(sin) - 1e-10);
    const width = expand ? extent(w, h) : w, height = expand ? extent(h, w) : h;
    checkDimensions(width, height);
    const out = new Uint8ClampedArray(width * height * 4);
    for (let y = 0, i = 0; y < height; y++) {
      const dy = y - (height - 1) / 2;
      for (let x = 0; x < width; x++, i += 4) {
        const dx = x - (width - 1) / 2;
        const sx = (w - 1) / 2 + cos * dx - sin * dy;
        const sy = (h - 1) / 2 + sin * dx + cos * dy;
        if (interpolation === 'nearest') {
          const u = Math.round(sx), v = Math.round(sy);
          if (u >= 0 && v >= 0 && u < w && v < h) {
            const at = (v * w + u) * 4;
            for (let c = 0; c < 4; c++) out[i + c] = pixels[at + c];
          }
          continue;
        }
        const left = Math.floor(sx), top = Math.floor(sy);
        const fx = sx - left, fy = sy - top;
        let red = 0, green = 0, blue = 0, alpha = 0;
        // Interpolate premultiplied colours so an invisible pixel cannot tint edges.
        for (let k = 0; k < 4; k++) {
          const u = left + (k & 1), v = top + (k >> 1);
          if (u < 0 || v < 0 || u >= w || v >= h) continue;
          const at = (v * w + u) * 4;
          const weight = (k & 1 ? fx : 1 - fx) * (k & 2 ? fy : 1 - fy) * pixels[at + 3];
          red += pixels[at] * weight;
          green += pixels[at + 1] * weight;
          blue += pixels[at + 2] * weight;
          alpha += weight;
        }
        if (alpha > 0) {
          out[i] = red / alpha;
          out[i + 1] = green / alpha;
          out[i + 2] = blue / alpha;
          out[i + 3] = alpha;
        }
      }
    }
    return {width, height, pixels: out};
  }

  function apply(source, options) {
    const {width, height, pixels} = source;
    checkDimensions(width, height);
    if (!(pixels instanceof Uint8ClampedArray) || pixels.length !== width * height * 4) {
      throw Error('Expected an 8-bit RGBA image.');
    }
    switch (options.tool) {
      case 'rotate': return rotate(source, options);
      case 'sharpen':
      case 'denoise': return filter(source, options);
      case 'grayscale':
      case 'dither':
      case 'noise':
      case 'equalize': return perPixel(source, options);
      default: throw Error('Choose an image operation.');
    }
  }

  return {apply, asciiArt, autoRows, checkDimensions, inspectFile, maxBytes};
})();

if (typeof module !== 'undefined' && module.exports) module.exports = ImageFilters;
if (typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope) {
  let source;
  self.onmessage = ({data}) => {
    if (data.source) { source = data.source; return; }
    const {id, options} = data;
    try {
      if (options.tool === 'dither' && options.format === 'ascii') {
        self.postMessage({id, art: ImageFilters.asciiArt(source, options)});
      } else {
        const result = ImageFilters.apply(source, options);
        self.postMessage({id, result}, [result.pixels.buffer]);
      }
    } catch (error) {
      self.postMessage({id, error: error.message});
    }
  };
}
