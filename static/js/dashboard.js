/**
 * HVAC EnergyCalc — Dashboard JavaScript
 * Real-time clock, sidebar toggle, and status polling.
 */

(function () {
    'use strict';

    // ── Clock ────────────────────────────────────────────────────────────
    function updateClock() {
        const el = document.getElementById('header-time');
        if (!el) return;
        const now = new Date();
        el.textContent = now.toLocaleTimeString('en-US', {
            hour: '2-digit', minute: '2-digit', second: '2-digit',
        });
    }
    updateClock();
    setInterval(updateClock, 1000);

    // ── Sidebar toggle (mobile) ──────────────────────────────────────────
    const toggle = document.getElementById('menu-toggle');
    const sidebar = document.getElementById('sidebar');
    if (toggle && sidebar) {
        toggle.addEventListener('click', function () {
            sidebar.classList.toggle('open');
        });
        // Close on outside click
        document.addEventListener('click', function (e) {
            if (sidebar.classList.contains('open') &&
                !sidebar.contains(e.target) &&
                e.target !== toggle) {
                sidebar.classList.remove('open');
            }
        });
    }

    // ── Number animation on stat cards ───────────────────────────────────
    function animateValues() {
        document.querySelectorAll('.stat-value').forEach(function (el) {
            const text = el.textContent.trim();
            const match = text.match(/^([\d.]+)/);
            if (!match) return;

            const target = parseFloat(match[1]);
            const suffix = text.replace(match[1], '');
            const duration = 800;
            const start = performance.now();

            function step(now) {
                const progress = Math.min((now - start) / duration, 1);
                const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
                const current = (target * eased).toFixed(
                    target % 1 === 0 ? 0 : 2
                );
                el.textContent = current + suffix;
                if (progress < 1) requestAnimationFrame(step);
            }

            requestAnimationFrame(step);
        });
    }
    animateValues();

    // ── Dashboard stats auto-refresh (every 30s) ─────────────────────────
    async function refreshStats() {
        try {
            const resp = await fetch('/api/v1/dashboard/stats/');
            if (!resp.ok) return;
            const data = await resp.json();

            const map = {
                'stat-devices': data.online_devices + '/' + data.total_devices,
                'stat-algorithms': String(data.total_algorithms),
                'stat-cop': data.avg_cop.toFixed(2),
                'stat-readings': String(data.total_readings_24h),
            };

            Object.keys(map).forEach(function (id) {
                const card = document.getElementById(id);
                if (!card) return;
                const valEl = card.querySelector('.stat-value');
                if (valEl) valEl.textContent = map[id];
            });
        } catch (e) {
            // Silent fail — stats will refresh next cycle
        }
    }

    // Only auto-refresh on the dashboard page
    if (document.getElementById('stat-devices')) {
        setInterval(refreshStats, 30000);
    }
})();
