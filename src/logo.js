(function () {
  'use strict';

  const header = document.querySelector('.site-header');
  const title = header.querySelector('.brand a:not(.logo)');
  function updateHeader() {
    const scrolled = window.scrollY > 0;
    header.classList.toggle('is-scrolled', scrolled);
    if (scrolled === title.hasAttribute('href')) return;
    if (scrolled) title.setAttribute('href', '#top');
    else title.removeAttribute('href');
  }
  updateHeader();
  window.addEventListener('scroll', updateHeader);
  window.addEventListener('pageshow', updateHeader);

  title.addEventListener('click', (event) => {
    if (!title.hasAttribute('href') || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (location.hash) history.replaceState(history.state, '', location.pathname + location.search);
    window.scrollTo({ top: 0 });
  });

  const button = header.querySelector('button.logo');
  const icon = button?.querySelector('img');
  const dialog = document.createElement('dialog');
  if (!dialog.showModal) return;
  dialog.className = 'logo-motion';
  const scene = document.createElement('button');
  scene.type = 'button';
  scene.setAttribute('aria-label', document.documentElement.lang === 'ja' ? '閉じる' : 'Close');
  dialog.append(scene);

  // 同じSVGの #p で空と地面を隠し、文字だけを動かす。
  const letter = new Image();
  letter.alt = '';
  letter.draggable = false;
  letter.style.transformOrigin = `${(17.9217 / 160) * 100}% 87.5%`;
  if (button) {
    letter.addEventListener('load', () => {
      button.disabled = false;
    });
    letter.src = icon.src + '#p';
    button.addEventListener('click', play);
  }

  const portrait = document.querySelector('.profile-icon');
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  if (portrait && ctx) {
    const enable = () => {
      const author = document.createElement('button');
      author.type = 'button';
      author.className = 'balance';
      author.setAttribute(
        'aria-label',
        document.documentElement.lang === 'ja' ? 'Tattがバランスを取るアニメーションを再生' : 'Play Tatt’s balancing animation',
      );
      author.setAttribute('aria-haspopup', 'dialog');
      portrait.replaceWith(author);
      author.append(portrait);
      author.addEventListener('click', play);
    };
    if (portrait.naturalWidth) enable();
    else portrait.addEventListener('load', enable, { once: true });
  }

  function ease(t) {
    const u = Math.max(0, Math.min(1, t));
    return u * u * (3 - 2 * u);
  }

  // 軸の右下をヒンジで固定。丸い部分が地面に接する角度は元のSVGに合わせる。
  const rest = (40.948 * Math.PI) / 180;
  const step = 1 / 480;

  function play(event) {
    if (dialog.open) return;
    const author = event.currentTarget !== button;
    const image = author ? portrait : icon;
    const rect = image.getBoundingClientRect();
    const size = Math.min(400, window.innerWidth - 32, window.innerHeight - 32);
    if (size <= 0) return;
    dialog.setAttribute('aria-label', event.currentTarget.getAttribute('aria-label'));
    dialog.classList.toggle('balance-motion', author);
    scene.replaceChildren(author ? canvas : letter);
    const draw = author ? balance(ctx, image) : null;
    if (author) {
      canvas.width = canvas.height = Math.ceil(size * Math.min(window.devicePixelRatio, 3));
      ctx.scale(canvas.width / 400, canvas.width / 400);
    }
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
        if (window.scrollX === startScrollX && window.scrollY === startScrollY) return;
        // 仕様ページの画像が遅れて読み込まれ、スクロール位置だけが補正された場合は続ける。
        if (author) {
          const current = image.getBoundingClientRect();
          if (Math.abs(current.top - rect.top) < 1 && Math.abs(current.left - rect.left) < 1) return;
        }
        stop();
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
    const duration = reduced ? 1.2 : author ? 5.7 : 3.25;
    let frame;
    dialog.classList.toggle('from-pointer', event.detail > 0);
    document.body.append(dialog);
    dialog.showModal();
    image.style.visibility = 'hidden';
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

      if (author) draw(reduced ? 1.42 : t);
      else tiltLetter(t);
      if (reduced) frame = window.setTimeout(stop, duration * 1000);
      else frame = requestAnimationFrame(tick);
    }

    function tiltLetter(t) {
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
    }

    function stop() {
      controller.abort();
      if (reduced) clearTimeout(frame);
      else cancelAnimationFrame(frame);
      dialog.close();
      dialog.remove();
      image.style.removeProperty('visibility');
      if (author) canvas.width = 0;
    }
  }

  const palette = [
    ['#bcaf00', '#a99900', '#895f00'],
    ['#487ebb', '#4074ad', '#080973'],
    ['#03bcbc', '#02acad', '#26358b'],
    ['#04bd04', '#00ac0a', '#006019'],
    ['#a5683f', '#975732', '#582600'],
  ];

  // 黄色い子の頭を足場にする。角度は減衰振動で下の段を追い、上の段ほど大きく揺れる。
  function balance(ctx, image) {
    const ratio = Math.cbrt(1 / 6);
    const angles = [0, 0, 0, 0, 0];
    const speeds = [0, 0, 0, 0, 0];
    let time = 0;
    return (t) => {
      while (time < t) {
        time += step;
        const d = Math.max(0, time - 0.72);
        angles[0] = 0.255 * Math.sin(3.1 * d) * ease(d / 0.48) * Math.exp(-0.44 * d) * (1 - ease((d - 2.2) / 0.84));
        for (let i = 1; i < angles.length; i++) {
          const omega = 8.6 - 0.7 * i;
          speeds[i] += step * omega * (omega * (angles[i - 1] - angles[i]) - 0.94 * speeds[i]);
          angles[i] += step * speeds[i];
        }
      }
      const edge = Math.min(t, 5.7 - t);
      const pull = ease((edge - 0.35) / 0.4);
      const reveal = ease((edge - 0.12) / 0.21);
      ctx.clearRect(0, 0, 400, 400);
      const sky = ctx.createLinearGradient(0, 0, 0, 400);
      sky.addColorStop(0, '#d6e7ff');
      sky.addColorStop(1, '#ffffff');
      ctx.globalAlpha = pull;
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, 400, 400);
      ctx.globalAlpha = 1;
      let x = 214.5 - 12 * pull;
      let y = 360 - 36 * pull;
      let size = (102 - 16 * pull) / ratio;
      const eye = 65 + 14 * pull;
      const upper = [];
      for (const [i, angle] of angles.entries()) {
        const cos = Math.cos(angle);
        const sin = Math.sin(angle);
        if (i === 0) {
          x -= 2 * size * sin;
          y += 2 * size * cos;
        } else {
          // 傾きの差に応じて接地している端を支点にし、手足が下の頭にめり込まないようにする。
          const prev = angles[i - 1];
          const pivot = size * Math.SQRT1_2 * (angle > prev ? 1.42 : -1);
          x += pivot * (Math.cos(prev) - cos);
          y += pivot * (Math.sin(prev) - sin);
        }
        const localEye = (eye - y) * cos - (214.5 - x) * sin;
        const args = [ctx, palette[i], x, y, size, sin, cos, eye, localEye];
        if (localEye > -2 * size) upper.push(args);
        else character(...args);
        x += 2 * size * sin;
        y -= 2 * size * cos;
        size *= ratio;
      }
      // 視点より上にある接地面は、下の子の頭で足元を隠す。
      for (const args of upper.reverse()) character(...args);
      if (reveal < 1) {
        ctx.globalAlpha = 1 - reveal;
        ctx.drawImage(image, 0, 0, 400, 400);
        ctx.globalAlpha = 1;
      }
    };
  }

  function character(ctx, [front, side, ink], x, y, size, sin, cos, eye, localEye) {
    // 原画の向きの立体を画面に平行な面内で傾け、全ての面を同じ視点から透視投影する。
    const halfDiagonal = size * Math.SQRT1_2;
    function point(a, b, z = 0.5) {
      const k = 980 / (980 - halfDiagonal * (z - a));
      const dx = halfDiagonal * (a + z);
      const dy = size * (b - 1);
      return [214.5 + (x - 214.5 + dx * cos - dy * sin) * k, eye + (y - eye + dx * sin + dy * cos) * k];
    }
    function face(color, ...points) {
      ctx.fillStyle = color;
      ctx.beginPath();
      for (const p of points) ctx.lineTo(...point(...p));
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }

    ctx.strokeStyle = ink;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.lineWidth = size * 0.032;
    if (localEye > -size) {
      for (const a of [-1.5, 0.5]) face(side, [a, 0], [a + 1, 0], [a + 1, 0, -0.5], [a, 0, -0.5]);
    }
    if (localEye > 0) face(side, [-0.5, 1], [0.5, 1], [0.5, 1, -0.5], [-0.5, 1, -0.5]);
    const hand = 0.92;
    const reach = 1;
    ctx.lineWidth = size * 0.016;
    face('#918845', [0.5, 0], [0.5, 0, 0.16], [hand, reach, 0.16], [hand, reach]);
    ctx.lineWidth = size * 0.032;
    face(side, [-0.5, 0], [-0.5, 1], [-0.5, 1, -0.5], [-0.5, 0, -0.5]);
    ctx.lineWidth = size * 0.016;
    face('#ffff8a', [-0.5, 0], [-0.5, 0, 0.16], [-hand, reach, 0.16], [-hand, reach]);
    ctx.lineWidth = size * 0.032;
    face(side, [-1.5, -1], [-1.5, 0], [-1.5, 0, -0.5], [-1.5, -1, -0.5]);
    if (localEye < -2 * size) {
      ctx.lineWidth = size * 0.008;
      face(front, [-1.5, -1], [1.5, -1], [1.5, -1, -0.5], [-1.5, -1, -0.5]);
      ctx.lineWidth = size * 0.032;
    }
    face(front, [-1.5, -1], [1.5, -1], [1.5, 0], [0.5, 0], [0.5, 1], [-0.5, 1], [-0.5, 0], [-1.5, 0]);
    ctx.lineWidth = size * 0.014;
    face('#bbbb5d', [-1.5, -0.79], [-1.5, -0.4], [-1.5, -0.4, 0.18], [-1.5, -0.79, 0.18]);
    for (const a of [-0.5, 0.1]) face('#bbbb5d', [a, 1, 0.72], [a + 0.4, 1, 0.72], [a + 0.4, 0.5, 0.72], [a, 0.5, 0.72]);
    for (const a of [-0.79, 0.79]) face(ink, [a - 0.085, -0.74], [a + 0.085, -0.74], [a + 0.085, -0.37], [a - 0.085, -0.37]);
    ctx.lineWidth = size * 0.044;
    ctx.beginPath();
    ctx.moveTo(...point(-0.24, -0.24));
    ctx.quadraticCurveTo(...point(0, -0.01), ...point(0.24, -0.24));
    ctx.stroke();
  }
})();
