'use strict';

(() => {
  const $ = id => document.getElementById(id);
  const input = $('sourceCanvas'), result = $('resultCanvas');
  const preview = $('workspace'), status = $('status');
  const toolButtons = [...document.querySelectorAll('[data-tool]')];
  const viewButtons = [...document.querySelectorAll('button[data-view]')];
  const descriptions = {
    dither: 'Turn tones into a regular dot pattern with two or four shades.',
    rotate: 'Turn counterclockwise with positive angles. Outside pixels stay transparent.',
    denoise: 'Use a median to remove isolated specks or an average to soften edges.',
    sharpen: 'Boost the difference between your image and its smoothed version.',
    grayscale: 'Give channels equal weight or use a green-sensitive luminance estimate.',
    equalize: 'Spread brightness across the available range. Strong adjustments may clip colors.',
    noise: 'Add a seeded grain pattern. The same settings repeat the same pattern here.'
  };
  const sample = new Image();
  sample.src = 'editor-sample.png';
  const formatButtons = [...document.querySelectorAll('[data-format]')];
  const textStage = $('textStage'), art = $('art');
  const imageHint = $('previewHint').textContent;
  let format = 'image', textResult = null, fitText = true;
  let original = null, steps = 0, tool = 'dither';
  let worker, active = false, queued, timer, revision = 0, upload = 0;
  let loaded = false, reading = false, processing = false, ready = false, encoding = false;

  function warning(text = '') {
    $('warning').hidden = !text;
    $('warning').textContent = text;
  }

  function syncButtons() {
    const locked = !ready || reading || encoding || !loaded;
    $('savePNG').disabled = locked || textMode();
    $('apply').disabled = locked || !tool || textMode();
    for (const id of ['copyText', 'selectText', 'downloadText']) {
      $(id).disabled = locked || !textMode() || !textResult;
    }
    $('revert').disabled = !loaded || reading || (!steps && !tool);
    preview.setAttribute('aria-busy', String(reading || processing));
  }

  function textMode() { return tool === 'dither' && format === 'ascii'; }

  // Scale only the preview. Text dimensions, spaces and newlines never change.
  function layoutText() {
    if (textStage.hidden || !textResult) return;
    const w = Math.max(art.offsetWidth, 1), h = Math.max(art.offsetHeight, 1);
    const availableW = textStage.clientWidth, availableH = textStage.clientHeight;
    const scale = fitText ? Math.max(.001, Math.min((availableW - 16) / w, (availableH - 16) / h, 2)) : 1;
    const x = Math.max(8, (availableW - w * scale) / 2);
    const y = Math.max(8, (availableH - h * scale) / 2);
    art.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + scale + ')';
  }

  function showView(name) {
    if (textMode() && name === 'split') name = 'result';
    preview.dataset.view = name;
    textStage.hidden = !textMode() || name !== 'result';
    $('fitText').hidden = textStage.hidden;
    layoutText();
    $('divider').disabled = name !== 'split';
    for (const button of viewButtons) {
      button.setAttribute('aria-pressed', String(button.dataset.view === name));
    }
  }

  function updateSplit() {
    const value = $('divider').value;
    preview.style.setProperty('--split', value + '%');
    $('divider').setAttribute('aria-valuetext', value + '% input, ' + (100 - value) + '% result');
  }

  function settings() {
    const options = {tool, format};
    for (const el of document.querySelectorAll('#settings [data-for]:not([hidden]) input, #settings [data-for]:not([hidden]) select')) {
      if (el.disabled) continue;
      if (el.type === 'checkbox') options[el.id] = el.checked;
      else if (el.type === 'text') options[el.id] = el.value;
      else if (el.tagName === 'SELECT' && el.id !== 'levels' && el.id !== 'kernel') options[el.id] = el.value;
      else options[el.id] = el.value === '' ? NaN : Number(el.value);
    }
    return options;
  }

  function updateTool(name) {
    const wasText = preview.dataset.output === 'ascii';
    tool = name;
    const isText = textMode();
    preview.dataset.output = isText ? 'ascii' : 'image';
    if (!isText) {
      textResult = null;
      art.textContent = '';
    }
    $('savePNG').hidden = $('apply').hidden = isText;
    $('textActions').hidden = !isText;
    $('previewHint').textContent = isText
      ? 'Text never wraps. Turn off Fit to scroll at full size. Auto rows assumes characters twice as tall as wide.'
      : imageHint;
    for (const button of formatButtons) {
      button.setAttribute('aria-pressed', String(button.dataset.format === format));
    }
    for (const button of viewButtons) {
      button.hidden = isText && button.dataset.view === 'split';
      if (button.dataset.view === 'result') button.textContent = isText ? 'Text' : 'Result';
    }
    if (wasText !== isText) showView(isText ? 'result' : 'split');
    for (const button of toolButtons) {
      const selected = button.dataset.tool === name;
      button.setAttribute('aria-pressed', String(selected));
      if (selected) $('toolName').textContent = button.textContent;
    }
    for (const control of document.querySelectorAll('#settings [data-for]')) {
      const targets = control.dataset.for.split(' ');
      control.hidden = !targets.includes(name) && !(name === 'dither' && targets.includes(isText ? 'ascii' : 'dither-image'));
    }
    if (!name) $('toolName').textContent = 'Choose a tool';
    $('description').textContent = isText
      ? 'Turn brightness into characters. Set each side to 1–512. Unlock rows to stretch the grid.'
      : descriptions[name] || 'Select another operation or download the current image.';
  }

  function size(canvas) { return canvas.width + ' × ' + canvas.height; }

  function displayReady() {
    $('outputSize').textContent = textMode()
      ? textResult.columns + ' × ' + textResult.rows + ' chars' : size(result);
    status.textContent = (steps ? 'Applied steps: ' + steps + ' · ' : '') + 'Ready to save';
    processing = false;
    ready = true;
    syncButtons();
  }

  function failed(message) {
    warning(message);
    processing = false;
    ready = false;
    status.textContent = message;
    $('outputSize').textContent = '—';
    syncButtons();
  }

  function sendNext() {
    if (active || !queued || !worker) return;
    active = true;
    worker.postMessage(queued);
    queued = null;
  }

  function startWorker() {
    worker = new Worker('filters.js');
    worker.onmessage = ({data}) => {
      active = false;
      // An older, expensive job may finish after a new file or slider input.
      // Only the latest revision can re-enable Apply or Download.
      if (data.id === revision) {
        if (data.error) failed(data.error);
        else if (data.art) {
          textResult = data.art;
          textStage.dataset.paper = $('background').value;
          art.textContent = textResult.text;
          layoutText();
          displayReady();
        } else {
          try {
            const {width, height, pixels} = data.result;
            result.width = width;
            result.height = height;
            result.getContext('2d').putImageData(new ImageData(pixels, width, height), 0, 0);
            displayReady();
          } catch {
            failed('Could not display this result. Try a smaller image.');
          }
        }
      }
      sendNext();
    };
    worker.onerror = () => {
      worker.terminate();
      worker = null;
      active = false;
      failed('The image worker stopped. Reload the page and try a smaller image.');
    };
  }

  function requestRender(delay = 0) {
    for (const output of $('settings').querySelectorAll('output')) {
      const key = output.htmlFor[0];
      output.value = $(key).value + ({angle: '°', amount: '×', strength: '%'}[key] || '');
    }
    if (!loaded || reading || !tool) return;
    if (!worker) return failed('Image processing requires a working local worker. Reload the page over HTTP.');
    const id = ++revision;
    clearTimeout(timer);
    queued = null;
    ready = false;
    processing = true;
    status.textContent = 'Processing on this device…';
    syncButtons();
    if (textMode()) {
      const columns = Number($('columns').value);
      const rows = $('rows');
      rows.disabled = $('autoRows').checked;
      if (rows.disabled) {
        rows.value = Number.isInteger(columns) && columns > 0 && columns <= 512
          ? ImageFilters.autoRows(input.width, input.height, columns) : '';
      }
      textResult = null;
      art.textContent = '';
      $('outputSize').textContent = '—';
    }
    const options = settings();
    timer = setTimeout(() => {
      if (id !== revision) return;
      queued = {id, options};
      sendNext();
    }, delay);
  }

  function install(source, width, height) {
    ImageFilters.checkDimensions(width, height);
    ++revision;
    clearTimeout(timer);
    queued = null;
    input.width = width;
    input.height = height;
    const context = input.getContext('2d', {willReadFrequently: true});
    context.drawImage(source, 0, 0);
    const pixels = context.getImageData(0, 0, width, height).data;
    worker.postMessage({source: {width, height, pixels}}, [pixels.buffer]);
    $('inputSize').textContent = size(input);
    preview.dataset.portrait = String(height > width);
    loaded = true;
    reading = false;
    warning();
    if (tool) {
      // Do not show the previous file while a new result is being computed.
      result.width = width;
      result.height = height;
      result.getContext('2d').drawImage(input, 0, 0);
      requestRender();
    } else {
      if (source !== result) {
        result.width = width;
        result.height = height;
        result.getContext('2d').drawImage(input, 0, 0);
      }
      displayReady();
    }
  }

  async function openImage(file, revert = false) {
    if (!worker) return failed('Open this editor from its website or a local HTTP server.');
    const id = ++upload;
    let bitmap;
    reading = true;
    status.textContent = 'Opening image…';
    syncButtons();
    try {
      let source, width, height;
      if (file) {
        if (!file.size || file.size > ImageFilters.maxBytes) throw Error('Choose a nonempty file up to 20 MiB.');
        const buffer = await file.arrayBuffer();
        if (id !== upload) return;
        const header = ImageFilters.inspectFile(buffer);
        try {
          bitmap = await createImageBitmap(new Blob([buffer], {type: header.type}));
        } catch {
          throw Error('The browser could not decode this image. Try another PNG, JPEG or WebP.');
        }
        source = bitmap;
        ({width, height} = bitmap);
        ImageFilters.checkDimensions(width, height);
      } else {
        await sample.decode();
        source = sample;
        width = source.naturalWidth;
        height = source.naturalHeight;
      }
      if (id !== upload) return;
      steps = 0;
      if (revert) updateTool('');
      else if (!tool) updateTool('dither');
      install(source, width, height);
      original = file;
      $('filename').textContent = file ? file.name : 'Editor sample';
      showView(revert ? 'result' : 'split');
    } catch (error) {
      if (id !== upload) return;
      reading = false;
      const message = error instanceof DOMException ? 'Unable to open the image.' : error.message;
      warning(message + (loaded ? ' Previous input retained.' : ''));
      status.textContent = loaded ? 'Still editing the previous image.' : 'Choose an image to begin.';
      if (loaded && !ready && tool) requestRender();
      syncButtons();
    } finally {
      bitmap?.close();
    }
  }

  for (const button of viewButtons) button.addEventListener('click', () => showView(button.dataset.view));
  $('divider').addEventListener('input', updateSplit);
  for (const button of toolButtons) button.addEventListener('click', () => {
    warning();
    updateTool(button.dataset.tool);
    if (preview.dataset.view === 'original') showView('split');
    requestRender();
  });
  for (const button of document.querySelectorAll('[data-angle]')) {
    button.addEventListener('click', () => {
      $('angle').value = button.dataset.angle;
      warning();
      requestRender();
    });
  }
  $('settings').addEventListener('input', event => {
    warning();
    requestRender(event.target.type === 'range' ? 85 : 0);
  });
  $('browse').addEventListener('click', () => $('file').click());
  $('file').addEventListener('change', () => {
    const file = $('file').files[0];
    $('file').value = '';
    if (file) openImage(file);
  });
  $('sample').addEventListener('click', () => openImage(null));
  $('revert').addEventListener('click', () => openImage(original, true));
  $('apply').addEventListener('click', () => {
    if (!ready || reading || !tool || textMode()) return;
    steps++;
    updateTool('');
    install(result, result.width, result.height);
    showView('result');
    toolButtons[0].focus();
  });
  $('savePNG').addEventListener('click', () => {
    if (!ready || reading || encoding || textMode()) return;
    encoding = true;
    const id = revision, name = 'image-lab-' + (tool || 'result') + '.png';
    syncButtons();
    result.toBlob(blob => {
      encoding = false;
      syncButtons();
      if (id !== revision || reading) return;
      if (!blob) return warning('The browser could not encode this result. Try a smaller image.');
      download(blob, name);
    }, 'image/png');
  });
  function download(blob, name) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.download = name;
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  function selectText() {
    if (!ready || !textResult) return;
    showView('result');
    textStage.focus();
    const range = document.createRange();
    range.selectNodeContents(art);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    status.textContent = 'Text selected. Press Ctrl+C or ⌘C, or use Copy in the selection menu.';
  }

  for (const button of formatButtons) button.addEventListener('click', () => {
    format = button.dataset.format;
    warning();
    updateTool('dither');
    if (textMode()) showView('result');
    requestRender();
  });
  $('resetRamp').addEventListener('click', () => {
    $('ramp').value = $('ramp').defaultValue;
    warning();
    requestRender();
  });
  $('fitText').addEventListener('click', () => {
    fitText = !fitText;
    textStage.dataset.fit = String(fitText);
    textStage.scrollTo(0, 0);
    $('fitText').setAttribute('aria-pressed', String(fitText));
    $('fitText').textContent = fitText ? 'Fit: on' : 'Fit: off';
    layoutText();
  });
  $('selectText').addEventListener('click', selectText);
  textStage.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'a') {
      event.preventDefault();
      selectText();
    }
  });
  $('copyText').addEventListener('click', async () => {
    if (!ready || !textResult || reading) return;
    const id = revision;
    try {
      await navigator.clipboard.writeText(textResult.text);
      if (id === revision) status.textContent = 'Text copied.';
    } catch {
      // Clipboard access may be unavailable on HTTP or denied by the browser.
      if (id === revision) selectText();
    }
  });
  $('downloadText').addEventListener('click', () => {
    if (!ready || !textResult || reading) return;
    download(new Blob([textResult.text], {type: 'text/plain;charset=utf-8'}), 'image-lab-dither.txt');
  });
  new ResizeObserver(layoutText).observe(preview);

  document.addEventListener('dragover', event => {
    event.preventDefault();
    if (event.dataTransfer.types.includes('Files')) $('dropHint').hidden = false;
  });
  document.addEventListener('dragleave', event => {
    if (!event.relatedTarget) $('dropHint').hidden = true;
  });
  document.addEventListener('drop', event => {
    event.preventDefault();
    $('dropHint').hidden = true;
    const files = event.dataTransfer.files;
    if (files.length !== 1) return warning('Drop one PNG, JPEG or WebP file at a time.');
    openImage(files[0]);
  });

  updateSplit();
  updateTool(tool);
  try {
    startWorker();
    openImage(null);
  } catch {
    failed('The editor needs Web Workers. Open the site over HTTP in a current browser.');
  }
})();
