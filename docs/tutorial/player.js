// The same Markdown remains readable on GitHub without JavaScript.
document.querySelectorAll('img[src$=".gif"]').forEach(img => {
  const button = document.createElement('button');
  const poster = document.createElement('canvas');
  poster.setAttribute('role','img');
  poster.setAttribute('aria-label',img.alt);
  const src = img.getAttribute('src');
  function stop() {
    poster.width = img.naturalWidth;
    poster.height = img.naturalHeight;
    poster.getContext('2d').drawImage(img, 0, 0);
    img.replaceWith(poster);
    button.textContent = 'Replay recording';
  }
  button.className = 'clip-toggle';
  button.textContent = 'Stop recording';
  button.type = 'button';
  button.onclick = () => {
    if (img.isConnected) return stop();
    const next = new URL(src, location.href);
    next.searchParams.set('play', Date.now());
    img.src = next.href;
    poster.replaceWith(img);
    button.textContent = 'Stop recording';
  };
  img.before(button);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    if (img.complete) stop();
    else img.addEventListener('load',stop,{once:true});
  }
});

const page = document.querySelector('.rst-content h1');
if (page?.id === '09-deploy-to-netlify') {
  const panel = document.createElement('section');
  panel.className = 'check';
  panel.innerHTML = `<h2>Check the export folder</h2>
    <p>Select the extracted folder. The check reads file names and index.html locally. Nothing is sent to a host.</p>
    <label>Website folder <input type="file" webkitdirectory multiple></label>
    <p role="status">Choose the folder containing index.html.</p>
    <a href="https://app.netlify.com/drop" target="_blank" rel="noopener noreferrer" hidden>Open Netlify Drop ↗</a>`;
  page.after(panel);
  const input = panel.querySelector('input');
  const status = panel.querySelector('[role=status]');
  const link = panel.querySelector('a');
  input.onchange = async () => {
    link.hidden = true;
    const files = input.files;
    const paths = new Map(Array.from(files, f => [f.webkitRelativePath.split('/').slice(1).join('/'), f]));
    const index = paths.get('index.html');
    if (!index) {
      status.textContent = 'Missing index.html at the top level. Select the folder directly containing it.';
      return;
    }
    const extra = Array.from(paths.keys()).filter(p => !/^(index\.html|media\/\d+\.(mp4|vtt))$/.test(p));
    if (extra.length) {
      status.textContent = 'Unexpected files found. Check the contents or extract a fresh export into an empty folder.';
      return;
    }
    try {
      const html = await index.text();
      if (files !== input.files) return;
      const refs = Array.from(html.matchAll(/\bsrc=["'](media\/[^"']+)["']/gi), m => m[1]);
      if (refs.some(path => !paths.get(path)?.size)) {
        status.textContent = 'Missing or empty media. Extract the entire ZIP and keep the media folder beside index.html.';
        return;
      }
      if (!html.includes('<main>') || !html.includes('id="contents"')) {
        status.textContent = 'This does not look like a Course Kit static export. Check your download.';
        return;
      }
      status.textContent = 'Folder layout checked. Review the content for privacy, then drag this folder into Netlify Drop.';
      link.hidden = false;
    } catch {
      status.textContent = 'Could not read the file. Extract the ZIP and select the folder again.';
    }
  };
} else if (page?.id === 'from-your-notes-to-a-live-course' || page?.id === '10-test-as-a-student') {
  const demo = document.createElement('a');
  demo.href = 'demo/index.html';
  demo.textContent = 'Try the finished student example ↗';
  demo.className = 'demo';
  demo.target = '_blank';
  demo.rel = 'noopener';
  page.after(demo);
}
