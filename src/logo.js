(function () {
  'use strict';

  const button = document.querySelector('.logo');
  const icon = button.querySelector('img');
  const dialog = document.createElement('dialog');
  if (!dialog.showModal) return;
  dialog.className = 'logo-motion';
  dialog.setAttribute('aria-label', button.getAttribute('aria-label'));
  const scene = document.createElement('button');
  scene.type = 'button';
  scene.setAttribute('aria-label', document.documentElement.lang === 'ja' ? '閉じる' : 'Close');
  dialog.append(scene);

  // 同じSVGの #p で空と地面を隠し、文字だけを動かす。
  const letter = new Image();
  letter.alt = '';
  letter.draggable = false;
  letter.style.transformOrigin = `${(17.9217 / 160) * 100}% 87.5%`;
  scene.append(letter);
  letter.addEventListener('load', () => {
    button.disabled = false;
  });
  letter.src = icon.src + '#p';
  button.addEventListener('click', play);

  function ease(t) {
    const u = Math.max(0, Math.min(1, t));
    return u * u * (3 - 2 * u);
  }

  // 軸の右下をヒンジで固定。丸い部分が地面に接する角度は元のSVGに合わせる。
  const rest = (40.948 * Math.PI) / 180;
  const step = 1 / 480;

  function play(event) {
    if (dialog.open) return;
    const rect = icon.getBoundingClientRect();
    const size = Math.min(400, window.innerWidth - 32, window.innerHeight - 32);
    if (size <= 0) return;
    scene.style.width = scene.style.height = `${size}px`;

    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const reduced = motion.matches;
    const controller = new AbortController();
    const { signal } = controller;
    dialog.addEventListener('click', stop, { signal });
    dialog.addEventListener('cancel', stop, { signal });
    motion.addEventListener('change', stop, { signal });
    // キーボードでのフォーカス移動に伴う、再生前の遅延したscrollイベントは無視する。
    const startScrollX = window.scrollX;
    const startScrollY = window.scrollY;
    window.addEventListener(
      'scroll',
      () => {
        if (window.scrollX !== startScrollX || window.scrollY !== startScrollY) stop();
      },
      { signal },
    );
    for (const type of ['pagehide', 'resize', 'orientationchange']) window.addEventListener(type, stop, { signal });
    document.addEventListener('visibilitychange', stop, { signal });
    dialog.addEventListener(
      'keydown',
      (e) => {
        if (e.key === 'Tab') stop();
      },
      { signal },
    );

    let angle = 0;
    let speed = 0;
    let simulationTime = 1.12; // 直立して一呼吸置いた後に手を離す。
    const start = performance.now();
    const duration = reduced ? 1.2 : 3.25;
    let frame;
    dialog.classList.toggle('from-pointer', event.detail > 0);
    document.body.append(dialog);
    dialog.showModal();
    icon.style.visibility = 'hidden';
    tick(start);

    function tick(now) {
      const t = reduced ? 1 : Math.max(0, (now - start) / 1000);
      if (t >= duration) {
        stop();
        return;
      }

      const zoom = reduced ? 1 : ease(Math.min(t, duration - t) / 0.32);
      const x = rect.left + ((window.innerWidth - size) / 2 - rect.left) * zoom;
      const y = rect.top + ((window.innerHeight - size) / 2 - rect.top) * zoom;
      dialog.style.backgroundColor = `rgb(255 255 255 / ${zoom})`;
      scene.style.transform = `translate(${x}px, ${y}px) scale(${zoom + ((1 - zoom) * rect.width) / size})`;

      // 重力によるトルクを一定の時間刻みで積分する。
      // 160角の原画で一様な密度としたとき、直立時の重心は支点から右に19.855、上に86.53。
      // 支点まわりの慣性モーメントを質量で割った値は10568。
      while (simulationTime < t && (angle < rest || speed < 0)) {
        const arm = 19.855 * Math.cos(angle) + 86.53 * Math.sin(angle);
        speed += ((1150 * arm) / 10568) * step;
        angle += speed * step;
        if (angle >= rest) {
          angle = rest;
          speed = speed > 0.2 ? -speed * 0.5 : 0;
        }
        simulationTime += step;
      }

      // 直立時は元の枠より背が高いので、起こす間だけ少し引き、静止後に寄る。
      const lift = ease((t - 0.4) / 0.56);
      const pull = lift * (1 - ease((t - 2.52) / 0.34));
      letter.style.transform = `translateX(${14 * pull}%) scale(${1 - 0.2 * pull}) rotate(${angle - rest * lift}rad)`;
      if (reduced) frame = window.setTimeout(stop, duration * 1000);
      else frame = requestAnimationFrame(tick);
    }

    function stop() {
      controller.abort();
      if (reduced) clearTimeout(frame);
      else cancelAnimationFrame(frame);
      dialog.close();
      dialog.remove();
      icon.style.removeProperty('visibility');
    }
  }
})();
