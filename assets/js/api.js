// FitTrack API client: one place for the server address, the login session and errors.
// Load it BEFORE your page script:  <script src="../assets/js/api.js"></script>
const API = (() => {
  const IS_LOCAL = ['localhost', '127.0.0.1'].includes(location.hostname);
  const BASE = window.FITTRACK_API || (IS_LOCAL ? 'http://127.0.0.1:8000' : 'https://fittrack-api.onrender.com');
  const KEY = 'fittrack_session';
  // Folder that holds login.html, worked out from where this script was loaded.
  const ROOT = document.currentScript ? new URL('../../', document.currentScript.src).href : '';

  class ApiError extends Error {
    constructor(message, status) { super(message); this.status = status; }
  }

  const session = () => { try { return JSON.parse(localStorage.getItem(KEY)); } catch (e) { return null; } };
  const save = s => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) { /* storage blocked */ } };
  const clear = () => { try { localStorage.removeItem(KEY); } catch (e) { /* storage blocked */ } };
  const loginUrl = () => ROOT + 'login.html';

  function message(detail) {
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      return detail.map(d => ((d.loc || []).slice(1).join(' ') + ' ' + d.msg).trim()).join('. ');
    }
    return 'Something went wrong. Please try again.';
  }

  async function request(method, path, body) {
    const s = session();
    const headers = {};
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (s) headers.Authorization = 'Bearer ' + s.token;
    let res;
    try {
      res = await fetch(BASE + path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
    } catch (e) {
      throw new ApiError('Cannot reach the server. Check that the backend is running.', 0);
    }
    if (res.status === 204) return null;
    let data = null;
    try { data = await res.json(); } catch (e) { /* no body */ }
    if (!res.ok) {
      // Expired or invalid session: go back to the sign-in page.
      if (res.status === 401 && s && path !== '/auth/login') { clear(); location.href = loginUrl(); }
      throw new ApiError(message(data && data.detail), res.status);
    }
    return data;
  }

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // Browser-side guard. It only improves the experience: the SERVER enforces every permission.
  function guard(roles) {
    const s = session();
    if (!s || !roles.includes(s.user.role)) { location.replace(loginUrl()); return false; }
    return true;
  }

  function fillUser() {
    const s = session();
    if (!s) return;
    const u = s.user, set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    set('uName', u.name);
    set('uId', u.member_id || u.email || '');
    set('uAvatar', (u.name || '?').trim().charAt(0).toUpperCase());
  }

  // Clicking any "Log out" link clears the saved session first.
  // Receptionists do not see the admin-only pages in the menu.
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.sidebar a[href$="login.html"]').forEach(a => a.addEventListener('click', clear));
    const s = session();
    if (s && s.user.role === 'receptionist') {
      document.querySelectorAll('.sidebar .nav a').forEach(a => {
        if (/(receptionists|trainers|reports|settings)\.html$/.test(a.getAttribute('href') || '')) a.style.display = 'none';
      });
      document.querySelectorAll('.sidebar .nav .group').forEach(g => {   // hide a heading whose links are all hidden
        let el = g.nextElementSibling, any = false;
        while (el && !el.classList.contains('group')) { if (el.style.display !== 'none') any = true; el = el.nextElementSibling; }
        if (!any) g.style.display = 'none';
      });
    }
  });

  return {
    BASE, ApiError, esc, session, clear, guard, fillUser, loginUrl,
    get: p => request('GET', p),
    post: (p, b) => request('POST', p, b === undefined ? {} : b),
    put: (p, b) => request('PUT', p, b),
    del: p => request('DELETE', p),
    async login(identifier, password) {
      const data = await request('POST', '/auth/login', { identifier, password });
      save({ token: data.access_token, user: data.user });
      return data;
    }
  };
})();
