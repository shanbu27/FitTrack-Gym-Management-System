// FitTrack shared demo data.
// Trainers and members live in localStorage so every page reads the same list.
// In the backend phase, replace the read/write helpers with PHP/MySQL calls.
const FT = (() => {
  const KEY_T = 'fittrack_trainers_v1';
  const KEY_M = 'fittrack_members_v1';

  const PACKAGES = [
    { name: 'Monthly',  days: 30,  price: 1500 },
    { name: '3 Months', days: 90,  price: 4000 },
    { name: 'Yearly',   days: 365, price: 14000 }
  ];

  const SPECIALTIES = ['Strength Training', 'Cardio', 'Boxing', 'Weight Loss', 'Flexibility'];

  const seedTrainers = [
    { id: 1, name: 'Biruk Tadesse', phone: '0911 555 120', email: 'biruk@fittrack.local', spec: 'Strength Training', years: 5, schedule: 'Monday - Friday',   bio: 'I help members build strength, improve fitness, and develop proper exercise techniques.', active: true },
    { id: 2, name: 'Liya Assefa',   phone: '0922 640 118', email: 'liya@fittrack.local',  spec: 'Cardio',            years: 4, schedule: 'Monday - Saturday', bio: 'I help members improve cardiovascular fitness and overall endurance.',                    active: true },
    { id: 3, name: 'Samuel Worku',  phone: '0933 220 874', email: 'samuel@fittrack.local', spec: 'Boxing',           years: 6, schedule: 'Tuesday - Saturday', bio: 'I teach boxing fundamentals and help members improve coordination and fitness.',         active: false }
  ];

  const seedMembers = [
    { id: 'FT-0412', name: 'Hana Tesfaye',  phone: '0911 234 567', gender: 'Female', email: '', pkg: 'Monthly',  start: '2026-11-27', expires: '2026-12-27', status: 'active',   trainerId: 1 },
    { id: 'FT-0411', name: 'Abel Mekonnen', phone: '0911 402 311', gender: 'Male',   email: '', pkg: '3 Months', start: '2026-11-26', expires: '2027-02-24', status: 'active',   trainerId: 1 },
    { id: 'FT-0410', name: 'Selam Bekele',  phone: '0922 508 410', gender: 'Female', email: '', pkg: 'Monthly',  start: '2026-11-01', expires: '2026-11-30', status: 'active',   trainerId: 2 },
    { id: 'FT-0409', name: 'Dawit Alemu',   phone: '0933 409 118', gender: 'Male',   email: '', pkg: 'Yearly',   start: '2026-11-24', expires: '2027-11-24', status: 'active',   trainerId: null },
    { id: 'FT-0398', name: 'Yonas Girma',   phone: '0922 111 908', gender: 'Male',   email: '', pkg: 'Monthly',  start: '2026-10-13', expires: '2026-11-12', status: 'expired',  trainerId: null },
    { id: 'FT-0387', name: 'Meron Haile',   phone: '0933 450 221', gender: 'Female', email: '', pkg: 'Yearly',   start: '2026-08-03', expires: '2027-08-03', status: 'active',   trainerId: 2 },
    { id: 'FT-0301', name: 'Kidus Abebe',   phone: '0944 872 330', gender: 'Male',   email: '', pkg: '3 Months', start: '2026-03-03', expires: '2026-06-01', status: 'inactive', trainerId: null }
  ];

  const clone = v => JSON.parse(JSON.stringify(v));

  function read(key, seed) {
    try {
      const v = JSON.parse(localStorage.getItem(key));
      if (Array.isArray(v)) return v;
    } catch (e) { /* storage blocked or empty: use the seed */ }
    return clone(seed);
  }
  function write(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* storage blocked */ }
  }

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));

  const addDays = (d, n) => {
    const x = new Date(d + 'T00:00:00');
    x.setDate(x.getDate() + n);
    const y = x.getFullYear(), m = String(x.getMonth() + 1).padStart(2, '0'), day = String(x.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + day;
  };

  const date = d => d
    ? new Date(d + 'T00:00:00').toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
    : '-';

  const nextMemberId = list => {
    const max = list.reduce((n, m) => Math.max(n, parseInt(String(m.id).replace(/\D/g, ''), 10) || 0), 0);
    return 'FT-' + String(max + 1).padStart(4, '0');
  };

  return {
    PACKAGES, SPECIALTIES, esc, addDays, date, nextMemberId,
    getTrainers: () => read(KEY_T, seedTrainers),
    saveTrainers: v => write(KEY_T, v),
    getMembers: () => read(KEY_M, seedMembers),
    saveMembers: v => write(KEY_M, v)
  };
})();