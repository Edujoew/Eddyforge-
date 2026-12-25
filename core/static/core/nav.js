/* ══════════════════════════════════════
   EDDYFORGE — SHARED NAV & UI LOGIC
══════════════════════════════════════ */

window.addEventListener('DOMContentLoaded', () => {
  // ── 1. NAV TOGGLE LOGIC ──
  const toggle = document.getElementById('navToggle');
  const links  = document.getElementById('navLinks');

  const setMenuState = (isOpen) => {
    if (!toggle || !links) return;
    links.classList.toggle('open', isOpen);
    toggle.setAttribute('aria-expanded', String(isOpen));
    const icon = toggle.querySelector('i');
    if (icon) {
      icon.className = isOpen ? 'bi bi-x' : 'bi bi-list';
    }
  };

  if (toggle && links && !toggle.dataset.navBound) {
    toggle.dataset.navBound = '1';

    // Toggle menu open/close
    toggle.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      const nextOpen = !links.classList.contains('open');
      setMenuState(nextOpen);
    });

    // Close menu when clicking a link (important for mobile)
    links.querySelectorAll('a').forEach((a) => {
      a.addEventListener('click', () => setMenuState(false));
    });

    // Close menu when clicking anywhere outside the menu
    document.addEventListener('click', (e) => {
      if (!links.contains(e.target) && !toggle.contains(e.target)) {
        setMenuState(false);
      }
    });

    // Reset drawer if viewport widens past mobile breakpoint
    window.addEventListener('resize', () => {
      if (window.innerWidth > 900) {
        setMenuState(false);
      }
    }, { passive: true });
  }

  // ── 2. SCROLL REVEAL ANIMATION ──
  const reveals = document.querySelectorAll('.reveal');
  if (reveals.length > 0) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e, i) => {
        if (e.isIntersecting) {
          setTimeout(() => e.target.classList.add('visible'), i * 80);
          io.unobserve(e.target);
        }
      });
    }, { threshold: 0.1 });

    reveals.forEach((el) => io.observe(el));
  }

  // ── 3. NAV ACTIVE LINK STATE ──
  const currentPath = window.location.pathname;

  document.querySelectorAll('.nav-links a').forEach((a) => {
    let linkPath = '';
    try {
      linkPath = new URL(a.href, window.location.origin).pathname;
    } catch {
      return;
    }
    const isActive = linkPath === '/'
      ? currentPath === '/'
      : currentPath === linkPath || currentPath.startsWith(linkPath);
    if (isActive && !a.classList.contains('nav-cta')) {
      a.classList.add('active');
    }
  });

  // ── 4. NAV SCROLL EFFECT (DARKEN) ──
  const nav = document.querySelector('.nav-wrap');
  if (nav) {
    window.addEventListener('scroll', () => {
      nav.classList.toggle('scrolled', window.scrollY > 40);
    }, { passive: true });
  }
});