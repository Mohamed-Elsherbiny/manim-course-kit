const img = document.querySelector('.film img');
if (img) {
  const stop = document.getElementById('stop');
  const restart = document.getElementById('restart');
  const still = document.createElement('canvas');
  still.setAttribute('role','img');
  still.setAttribute('aria-label',img.alt);
  const path = img.src;
  function showStill() {
    if (!img.naturalWidth) return;
    still.width = img.naturalWidth;
    still.height = img.naturalHeight;
    still.getContext('2d').drawImage(img, 0, 0);
    img.replaceWith(still);
    stop.disabled = true;
    stop.textContent = 'Stopped';
  }
  stop.onclick = showStill;
  restart.onclick = () => {
    img.src = path + '?play=' + Date.now();
    if (still.isConnected) still.replaceWith(img);
    stop.disabled = false;
    stop.textContent = 'Stop';
  };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    if (img.complete) showStill();
    else img.addEventListener('load',showStill,{once:true});
  }
}
