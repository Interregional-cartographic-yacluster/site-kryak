/* Новогоднее оформление сайта КРЯК: гирлянда, снежная шапка на навигации,
   колпак на логотипе и падающий снег.
   Подключается на каждой странице перед </body>. */

(function () {
    'use strict';

    /* NY_FORCE = true — оформление включено всегда.
       Чтобы оно включалось автоматически только в сезон (1 декабря — 14 января),
       поставьте false. Параметр ?snow=off выключает оформление,
       ?snow=on включает независимо от сезона. */
    var NY_FORCE = true;

    var flag = '';
    try {
        flag = (new URLSearchParams(window.location.search).get('snow') || '').toLowerCase();
    } catch (e) { /* старые браузеры — просто продолжаем */ }

    var storedOff = false;
    try {
        storedOff = window.localStorage.getItem('kryak-newyear') === 'off';
    } catch (e) { /* приватный режим */ }

    if (flag === 'off' || storedOff) return;
    if (flag !== 'on' && !NY_FORCE) {
        var now = new Date();
        var month = now.getMonth();      // 0 — январь, 11 — декабрь
        var day = now.getDate();
        var inSeason = (month === 11 && day >= 1) || (month === 0 && day <= 14);
        if (!inSeason) return;
    }

    var reduced = window.matchMedia &&
        window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    /* --- Гирлянда --- */
    var garland = document.createElement('div');
    garland.className = 'ny-garland';
    garland.setAttribute('aria-hidden', 'true');
    document.body.appendChild(garland);

    /* --- Снежная шапка на навигации --- */
    var nav = document.querySelector('.site-nav');
    if (nav) {
        var cap = document.createElement('div');
        cap.className = 'ny-snowcap';
        cap.setAttribute('aria-hidden', 'true');
        nav.appendChild(cap);
    }

    /* --- Колпак Деда Мороза на логотипе --- */
    var brand = document.querySelector('.site-nav__brand');
    if (brand) {
        var hat = document.createElement('span');
        hat.className = 'ny-hat';
        hat.setAttribute('aria-hidden', 'true');
        hat.innerHTML =
            '<svg viewBox="0 0 24 18" xmlns="http://www.w3.org/2000/svg">' +
            '<path d="M5 14 C4 7 9 2.5 15 3.5 C19 4.2 21 8.5 20 14 Z" fill="#e63946"/>' +
            '<rect x="3" y="13" width="19" height="4" rx="2" fill="#ffffff"/>' +
            '<circle cx="15.5" cy="3.2" r="2.6" fill="#ffffff"/>' +
            '</svg>';
        brand.appendChild(hat);
    }

    if (reduced) return; // снег не анимируем при reduced motion

    /* --- Падающий снег --- */
    var canvas = document.createElement('canvas');
    canvas.className = 'ny-snow';
    canvas.setAttribute('aria-hidden', 'true');
    document.body.appendChild(canvas);
    var ctx = canvas.getContext('2d');
    if (!ctx) return;

    var W = 0, H = 0, flakes = [], t = 0, running = true;

    function newFlake(anywhere) {
        return {
            x: Math.random() * W,
            y: anywhere ? Math.random() * H : -8,
            r: 0.9 + Math.random() * 2.4,
            s: 0.35 + Math.random() * 1.0,
            drift: 0.15 + Math.random() * 0.55,
            phase: Math.random() * Math.PI * 2,
            o: 0.35 + Math.random() * 0.5
        };
    }

    function resize() {
        W = canvas.width = window.innerWidth;
        H = canvas.height = window.innerHeight;
        var target = Math.min(150, Math.max(30, Math.round((W * H) / 12000)));
        while (flakes.length < target) flakes.push(newFlake(true));
        if (flakes.length > target) flakes.length = target;
    }

    function frame() {
        if (!running) return;
        t += 0.008;
        ctx.clearRect(0, 0, W, H);
        ctx.fillStyle = '#ffffff';
        for (var i = 0; i < flakes.length; i++) {
            var f = flakes[i];
            f.y += f.s;
            f.x += Math.sin(t * 2 + f.phase) * f.drift * 0.5;
            if (f.y > H + 8 || f.x < -12 || f.x > W + 12) {
                flakes[i] = newFlake(false);
                continue;
            }
            ctx.globalAlpha = f.o;
            ctx.beginPath();
            ctx.arc(f.x, f.y, f.r, 0, 6.2832);
            ctx.fill();
        }
        ctx.globalAlpha = 1;
        window.requestAnimationFrame(frame);
    }

    resize();
    window.addEventListener('resize', resize);
    document.addEventListener('visibilitychange', function () {
        var wasRunning = running;
        running = !document.hidden;
        if (running && !wasRunning) window.requestAnimationFrame(frame);
    });
    window.requestAnimationFrame(frame);
})();
