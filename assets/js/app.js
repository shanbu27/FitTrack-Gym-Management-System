// FitTrack shared behaviour
document.addEventListener('DOMContentLoaded', () => {
  const sb = document.querySelector('.sidebar');
  document.querySelectorAll('[data-menu]').forEach(b => b.addEventListener('click', () => sb.classList.toggle('open')));

  document.querySelectorAll('[data-open]').forEach(b =>
    b.addEventListener('click', () => document.getElementById(b.dataset.open).classList.add('open')));
  document.querySelectorAll('[data-close]').forEach(b =>
    b.addEventListener('click', () => b.closest('.modal').classList.remove('open')));
  document.querySelectorAll('.modal').forEach(m =>
    m.addEventListener('click', e => { if (e.target === m) m.classList.remove('open'); }));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') document.querySelectorAll('.modal.open').forEach(m => m.classList.remove('open'));
  });

  const search = document.getElementById('tableSearch');
  const status = document.getElementById('statusFilter');
  function filter() {
    const q = (search?.value || '').toLowerCase();
    const s = status?.value || '';
    let shown = 0;
    document.querySelectorAll('#dataTable tbody tr:not(#emptyRow)').forEach(r => {
      const ok = r.textContent.toLowerCase().includes(q) && (!s || r.dataset.status === s);
      r.style.display = ok ? '' : 'none';
      if (ok) shown++;
    });
    const empty = document.getElementById('emptyRow');
    if (empty) empty.style.display = shown ? 'none' : '';
  }
  search?.addEventListener('input', filter);
  status?.addEventListener('change', filter);
});

function toast(msg, isErr) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.classList.toggle('err', !!isErr);
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2600);
}

function validateForm(form) {
  let ok = true;
  form.querySelectorAll('[required]').forEach(i => {
    const bad = !i.value.trim();
    i.closest('.field').classList.toggle('invalid', bad);
    if (bad) ok = false;
  });
  return ok;
}