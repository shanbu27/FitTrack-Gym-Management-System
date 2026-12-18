// Small display helpers shared by the member pages.
const UI = (() => {
  const pad = n => String(n).padStart(2, '0');
  const now = new Date();
  const today = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
  const fmtDate = s => s ? new Date(s + 'T00:00:00').toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : '-';
  const etb = n => Number(n).toLocaleString() + ' ETB';
  // k and v must already be escaped by the caller.
  const row = (k, v) => `<div style="display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px dashed var(--line)"><span style="color:var(--muted)">${k}</span><span style="text-align:right">${v}</span></div>`;
  const initials = name => String(name || '').split(' ').filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join('');
  const METHODS = { cash: 'Cash', telebirr: 'Telebirr', cbe: 'CBE Birr', bank: 'Bank transfer' };
  function payStatusBadge(status) {
    const s = String(status || 'paid').toLowerCase();
    if (s === 'paid') return '<span class="badge ok">Paid</span>';
    if (s === 'pending') return '<span class="badge warn">Pending</span>';
    if (s === 'failed') return '<span class="badge bad">Failed</span>';
    return '<span class="badge" style="background:rgba(144,151,163,.18);color:var(--muted)">Cancelled</span>';
  }
  function statusBadge(m) {
    if (m.status === 'active') {
      if (m.days_left != null && m.days_left <= 7) return '<span class="badge warn">' + (m.days_left === 0 ? 'Expires today' : 'Expires in ' + m.days_left + ' day' + (m.days_left === 1 ? '' : 's')) + '</span>';
      return '<span class="badge ok">Active</span>';
    }
    if (m.status === 'expired') return '<span class="badge bad">Expired</span>';
    if (m.status === 'pending') return '<span class="badge warn">Pending</span>';
    return '<span class="badge warn">Inactive</span>';
  }
  const failBox = msg => `<section class="card"><p style="color:var(--bad)">${API.esc(msg)}</p></section>`;
  return { today, thisMonth: today.slice(0, 7), fmtDate, etb, row, initials, METHODS, statusBadge, payStatusBadge, failBox };
})();
