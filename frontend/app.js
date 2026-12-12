const $ = (selector) => document.querySelector(selector);
const API = (window.RASANTARA_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const state = { mode: 'Resep', items: [], lastFocus: null };
const input = $('#searchInput');
const results = $('#results');
const notice = $('#notice');

function elt(tag, cls = '', text = '') {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text) node.textContent = text;
  return node;
}
function notify(message = '') {
  notice.textContent = message;
  notice.classList.toggle('hidden', !message);
}
function dish(title) {
  const t = title.toLowerCase();
  if (/soto|sup|sop|kuah|rawon|gulai|gule/.test(t)) return ['🥣', 'thumb-yellow'];
  if (/kangkung|sayur|bayam|pecel|tumis/.test(t)) return ['🥬', 'thumb-green'];
  if (/ayam|bebek|sate/.test(t)) return ['🍗', 'thumb-pink'];
  if (/ikan|udang|cumi|lele/.test(t)) return ['🐟', 'thumb-blue'];
  return ['🍛', 'thumb-sand'];
}
function showModal(item) {
  state.lastFocus = document.activeElement;
  const [emoji] = dish(item.title);
  const root = $('#modalContent');
  root.replaceChildren();
  const hero = elt('div', 'modal-hero');
  hero.append(elt('span', 'modal-hero-emoji', emoji));
  const heading = elt('div');
  heading.append(elt('span', 'modal-kicker', `RESEP NUSANTARA • PERINGKAT ${item.rank}`));
  const title = elt('h2', '', item.title); title.id = 'modalTitle';
  heading.append(title, elt('span', 'modal-score', `Skor pencarian: ${item.score.toFixed(4)}`));
  hero.append(heading); root.append(hero);
  for (const [name, values, className] of [['Bahan-bahan', item.ingredients, 'ingredients'], ['Langkah memasak', item.steps, 'steps']]) {
    const section = elt('section', 'modal-section');
    section.append(elt('h3', '', name));
    const list = elt('ol', `modal-list ${className}`);
    for (const value of values) list.append(elt('li', '', value));
    section.append(list); root.append(section);
  }
  if (/^https:\/\/cookpad\.com\/id\/resep\/\d+$/.test(item.source)) {
    const link = elt('a', 'source-button', 'Buka sumber resep ↗');
    link.href = item.source; link.target = '_blank'; link.rel = 'noopener noreferrer';
    root.append(link);
  }
  $('#recipeModal').classList.remove('hidden');
  document.body.classList.add('modal-open');
  $('.modal-close').focus();
}
function closeModal() {
  $('#recipeModal').classList.add('hidden');
  document.body.classList.remove('modal-open');
  state.lastFocus?.focus();
}
function card(item) {
  const [emoji, tint] = dish(item.title);
  const outer = elt('article', 'recipe-card');
  const thumb = elt('div', `recipe-thumb ${tint}`);
  thumb.append(elt('small', '', `#${String(item.rank).padStart(2,'0')}`), elt('span', '', emoji));
  const body = elt('div', 'recipe-content');
  body.append(elt('span', 'recipe-eyebrow', 'KOLEKSI RASA NUSANTARA'));
  body.append(elt('h3', 'recipe-title', item.title));
  body.append(elt('p', 'recipe-summary', item.ingredients.slice(0, 3).join(' · ') || 'Bahan dan langkah tersedia dalam detail resep.'));
  const footer = elt('div', 'recipe-footer');
  footer.append(elt('span', 'score', `Skor ${item.score.toFixed(4)}`));
  const button = elt('button', 'recipe-action', 'Lihat resep ↗');
  button.type = 'button'; button.addEventListener('click', () => showModal(item));
  footer.append(button); body.append(footer); outer.append(thumb, body);
  return outer;
}
function loading(on) {
  $('#searchButton').disabled = on;
  $('#searchButton').firstChild.textContent = on ? 'Mencari... ' : 'Cari resep ';
  $('#inspiration').classList.add('hidden');
  $('#emptyState').classList.add('hidden');
  results.classList.remove('hidden');
  results.replaceChildren(...(on ? Array.from({length:4},()=>elt('div','skeleton-card')) : []));
}
async function search(query = input.value) {
  const q = query.trim(); if (!q) { input.focus(); return; }
  input.value = q;
  const method = $('#methodSelect').value;
  const top_k = Number($('#topK').value);
  notify(''); loading(true);
  $('#resultsHeading').textContent = `Hasil untuk “${q}”`;
  $('#resultsSubheading').textContent = `${method} · ${top_k} hasil teratas`;
  $('#jelajah').scrollIntoView({ behavior: 'smooth', block:'start' });
  try {
    const response = await fetch(`${API}/api/search`, {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({query:q,method,top_k,mode:state.mode})
    });
    if (!response.ok) {
      const payload = await response.json().catch(()=>({}));
      throw new Error(payload.detail || `HTTP ${response.status}`);
    }
    const data = await response.json();
    if (!Array.isArray(data.results)) throw new Error('Format respons backend tidak valid.');
    state.items = data.results;
    results.replaceChildren(...data.results.map(card));
    $('#emptyState').classList.toggle('hidden', data.results.length !== 0);
    $('#resultsSubheading').textContent = `${data.results.length} resep ditemukan · ${method} · dari ${Number(data.corpus_size || 0).toLocaleString('id-ID')} dokumen`;
  } catch(error) {
    results.replaceChildren();
    notify(`Pencarian belum berhasil: ${error.message}. Pastikan server Python berjalan dan alamat API di config.js benar.`);
    $('#resultsSubheading').textContent = 'Backend belum tersedia untuk pencarian ini.';
  } finally { $('#searchButton').disabled = false; $('#searchButton').firstChild.textContent = 'Cari resep '; }
}
async function checkHealth() {
  const status = $('#apiStatus');
  try {
    const controller = new AbortController();
    const timer = setTimeout(()=>controller.abort(), 3500);
    const response = await fetch(`${API}/api/health`,{signal:controller.signal});
    clearTimeout(timer);
    if (!response.ok) throw new Error('offline');
    status.textContent = 'Mesin pencari terhubung';
    $('#apiDot').classList.remove('offline');
  } catch {
    status.textContent = 'Mode pratinjau UI';
    $('#apiDot').classList.add('offline');
  }
}
$('#searchForm').addEventListener('submit', (event) => {event.preventDefault(); search();});
for (const btn of document.querySelectorAll('[data-mode]')) {
  btn.addEventListener('click', () => {
    state.mode = btn.dataset.mode;
    document.querySelectorAll('[data-mode]').forEach((b)=>{
      b.classList.toggle('active',b===btn); b.setAttribute('aria-pressed',String(b===btn));
    });
    input.placeholder = state.mode === 'Bahan' ? 'Contoh: ayam, kecap, bawang...' : 'Coba: soto ayam, tumis kangkung, ayam pakai sereh...';
  });
}
for (const btn of document.querySelectorAll('[data-query]')) {
  btn.addEventListener('click',()=>{state.mode='Resep';document.querySelector('[data-mode="Resep"]').click();search(btn.dataset.query);});
}
document.querySelectorAll('[data-close]').forEach((el)=>el.addEventListener('click',closeModal));
document.addEventListener('keydown', (e)=>{
  if (e.key==='Escape' && !$('#recipeModal').classList.contains('hidden')) closeModal();
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase()==='k') {e.preventDefault();input.focus();}
});
checkHealth();
