const experiments = [
  ['grayscale', 'Grayscale', 'source', 'mean', 'The arithmetic mean weights red, green and blue equally. Compare the colored rings to their shades of gray.'],
  ['dither', 'Dither · 2', 'gray', 'binary', 'A repeating 4 × 4 threshold map represents tones with only black and white. Notice the texture on the ramp.'],
  ['dither', 'Dither · 4', 'gray', 'four', 'A 2 × 2 threshold map rounds the remainder between four intensities: 0, 85, 170 and 255.'],
  ['equalize', 'Equalize', 'source', 'equalized', 'Redistribute luminance using the cumulative histogram, then scale the color channels. Bright colors can clip.'],
  ['sharpen', 'Sharpen', 'source', 'sharpened', 'Amplify the difference from a 7 × 7 mean. Notice the halos next to hard edges.', '--filter average --amount 2'],
  ['rotate', 'Rotate', 'gray', 'rotated', 'Map pixels back through a 30° rotation and blend four neighbors. The black corners fall outside the source.', '--angle 30'],
  ['noise', 'Noise', 'gray', 'noisy', 'Independent Gaussian samples disrupt smooth regions. A fixed seed reproduces this pattern.', '--sigma 24 --seed 7'],
];
const $ = id => document.getElementById(id);

function select(button, [operation, title, source, result, explanation, flags = '']) {
  for (const item of $('choices').children) item.setAttribute('aria-pressed', String(item === button));
  $('title').textContent = title;
  $('explanation').textContent = explanation;
  $('before').src = source + '.png';
  $('before').alt = source === 'gray' ? 'Luminance of the synthetic chart' : 'Synthetic color chart';
  $('after').src = result + '.png';
  $('after').alt = title + ' result';
  $('download').href = result + '.png';
  $('command').textContent = ['python image_lab.py', operation, 'source.png', flags, '-o results'].filter(Boolean).join(' ');
}

for (const example of experiments) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = example[1];
  button.addEventListener('click', () => select(button, example));
  $('choices').append(button);
}
$('choices').firstChild.click();
$('split').addEventListener('input', event => {
  $('comparison').style.setProperty('--split', event.target.value + '%');
});
