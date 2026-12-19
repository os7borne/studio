/* Demo page: filter chips, and a gentle 3D tilt on the cards that follows the pointer. */
(function () {
  var chips = document.querySelectorAll('.fchip'), cards = document.querySelectorAll('.dcard');
  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      var f = c.getAttribute('data-f');
      chips.forEach(function (x) {
        var on = x === c;
        x.setAttribute('aria-pressed', on);
        x.style.background = on ? '#0b1f3f' : '#fff';
        x.style.color = on ? '#fff' : '#0c1b33';
        x.style.borderColor = on ? '#0b1f3f' : '#d6deea';
      });
      cards.forEach(function (k) {
        k.style.display = (f === 'all' || k.getAttribute('data-kind') === f) ? 'flex' : 'none';
      });
    });
  });
  var fine = window.matchMedia && matchMedia('(hover:hover) and (pointer:fine)').matches &&
    !matchMedia('(prefers-reduced-motion:reduce)').matches;
  if (!fine) return;
  cards.forEach(function (k) {
    var g = document.createElement('span');
    g.className = 'glare';
    k.appendChild(g);
    k.addEventListener('pointermove', function (e) {
      var r = k.getBoundingClientRect(), px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
      k.classList.add('tilt');
      k.style.transform = 'perspective(900px) rotateX(' + ((0.5 - py) * 12).toFixed(2) + 'deg) rotateY(' + ((px - 0.5) * 14).toFixed(2) + 'deg) scale(1.03)';
      k.style.setProperty('--gx', (px * 100) + '%');
      k.style.setProperty('--gy', (py * 100) + '%');
    });
    k.addEventListener('pointerleave', function () {
      k.classList.remove('tilt');
      k.style.transform = '';
    });
  });
})();
