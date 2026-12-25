(() => {
  if (globalThis.__er) return;
  const S = { n: 0, byId: new Map(), ids: new WeakMap(), prev: new Set() };
  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'HEAD', 'META', 'LINK', 'CANVAS', 'VIDEO', 'AUDIO', 'OBJECT', 'EMBED', 'IFRAME', 'svg', 'SVG']);
  const ROLES = new Set(['button', 'link', 'checkbox', 'radio', 'tab', 'menuitem', 'menuitemcheckbox', 'menuitemradio', 'option', 'switch', 'combobox', 'searchbox', 'textbox', 'slider', 'spinbutton', 'treeitem']);
  const PAYHOST = /(^|\.)(stripe\.com|stripe\.network|razorpay\.com|paypal\.com|braintreegateway\.com|braintree-api\.com|adyen\.com|checkout\.com|squareup\.com|payu\.in|paytm\.in|ccavenue\.com|cashfree\.com|juspay\.in|worldpay\.com|authorize\.net|klarna\.com|shopifycs\.com)$/;
  const clean = (s, n = 90) => { s = (s || '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
  const cs = el => getComputedStyle(el);
  const idOf = el => { let i = S.ids.get(el); if (!i) { i = ++S.n; S.ids.set(el, i); S.byId.set(i, el); } return i; };
  const isText = el => el.tagName === 'TEXTAREA' || el.isContentEditable || (el.tagName === 'INPUT' && !['submit', 'button', 'reset', 'checkbox', 'radio', 'file', 'image', 'range', 'color', 'hidden'].includes(el.type));
  const label = el => {
    const a = el.getAttribute('aria-label'); if (a && a.trim()) return clean(a);
    const by = el.getAttribute('aria-labelledby');
    if (by) { const r = el.getRootNode(); const t = by.split(/\s+/).map(i => (r.getElementById && r.getElementById(i) || {}).textContent || '').join(' '); if (t.trim()) return clean(t); }
    if (el.labels && el.labels.length) { const t = [...el.labels].map(l => l.contains(el) ? [...l.childNodes].filter(n => !n.contains(el)).map(n => n.textContent).join(' ') : l.innerText).join(' '); if (t.trim()) return clean(t); }
    return '';
  };
  const alt = el => (el.querySelector && ((el.querySelector('img[alt]') || {}).alt || (el.querySelector('svg title') || {}).textContent)) || '';
  const name = el => {
    if (el.tagName === 'INPUT' && ['submit', 'button', 'reset'].includes(el.type)) return clean(el.value || label(el) || el.type);
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) return label(el) || clean(el.placeholder) || clean(el.title) || clean(el.name);
    return label(el) || clean(el.innerText) || clean(el.title) || clean(alt(el));
  };
  const hintText = el => [el.name, el.id, el.placeholder, label(el), el.getAttribute('autocomplete')].join(' ').toLowerCase().replace(/[_-]+/g, ' ');
  const secret = el => {
    if (el.tagName !== 'INPUT') return false;
    const ac = (el.getAttribute('autocomplete') || '').toLowerCase(), h = hintText(el);
    return el.type === 'password' || /cc-|one-time-code|password/.test(ac) || /\b(cvv2?|cvc|csc|card ?(number|no)|cardnumber|security code|otp|one ?time (code|password|pin)|verification code|passcode|(upi|atm|card|login|security|enter) ?pin)\b/.test(h) || /\bpin\b(?! ?code)/.test(h);
  };
  const card = el => el.tagName === 'INPUT' && (/cc-/.test((el.getAttribute('autocomplete') || '').toLowerCase()) || /\b(cvv2?|cvc|csc|card ?(number|no)|cardnumber)\b/.test(hintText(el)));
  const personal = el => {
    const h = hintText(el), ac = (el.getAttribute('autocomplete') || '').toLowerCase();
    if (!isText(el)) return '';
    if (el.type === 'tel' || /\btel\b/.test(ac) || /\b(phone|mobile|contact) ?(number|no)?\b|whatsapp/.test(h)) return 'phone number';
    if (/\b(aadhaa?r|pan (number|card|no)|passport|ssn|social security|national id|driving licen[cs]e|tax id)\b/.test(h)) return 'ID number';
    if (/bday/.test(ac) || /\b(date of birth|dob|birth ?date|birthday)\b/.test(h)) return 'date of birth';
    if (searchy(el)) return '';
    if (/street-address|address-line/.test(ac) || (/\b(address|street|house|flat|apartment|landmark)\b/.test(h) && !/e ?-?mail|web|url|ip address/.test(h))) return 'address';
    return '';
  };
  // Only real search boxes. Words like "to" or "city" also sit on fields that send things, so they prove nothing.
  const searchy = el => el.type === 'search' || el.getAttribute('role') === 'searchbox' || !!el.closest('[role=search]') || /^(q|query|search|keywords?)$/i.test(el.name || '') ||
    [el.placeholder, label(el), el.title].some(t => /^\W*(search|find)\b/i.test(t || '') && !/reply|message|comment|answer/i.test(t));
  // "I'm not a robot" boxes and picture puzzles, whether in their own frame or drawn by the page
  const robot = el => /\/recaptcha\/|hcaptcha\.com|challenges\.cloudflare\.com|arkoselabs|funcaptcha/.test(location.href) ||
    /captcha|\bnot a (ro)?bot\b|\bi( a|')?m (a )?human\b|\bverify (that )?you( a|')re (a )?(human|person)\b|characters (you see|shown|in the (image|picture))/i.test([hintText(el), name(el), isText(el) ? '' : clean(el.innerText, 80)].join(' ').replace(/’/g, "'"));
  const freeText = el => !searchy(el) && (el.tagName === 'TEXTAREA' || el.isContentEditable ||
    (isText(el) && /\b(message|reply|comment|chat|say something|write (something|a|to)|what'?s (happening|on your mind))\b/.test(hintText(el))));
  const form = el => {
    const f = el.form || el.closest('form'); if (!f) return null;
    const x = [...f.elements || []].filter(e => e.type !== 'hidden');
    return { method: (f.getAttribute('method') || 'get').toLowerCase(), action: f.action && f.action.baseVal === undefined ? String(f.action) : '', fields: x.filter(isText).length,
      password: x.some(e => e.type === 'password' && e.offsetParent), card: x.some(card), freetext: x.some(freeText), personal: x.some(e => personal(e)),
      search: x.some(isText) && x.filter(isText).every(searchy) };
  };
  const interactive = (el, st) => {
    const t = el.tagName;
    if (t === 'A') return el.hasAttribute('href') || el.hasAttribute('onclick') || ROLES.has(el.getAttribute('role'));
    if (['BUTTON', 'SELECT', 'TEXTAREA', 'SUMMARY'].includes(t)) return true;
    if (t === 'INPUT') return el.type !== 'hidden';
    if (ROLES.has(el.getAttribute('role'))) return true;
    if (el.isContentEditable) return !(el.parentElement && el.parentElement.isContentEditable);
    if (t === 'LABEL') { const c = el.control; if (!c) return false; const r = c.getBoundingClientRect(); return r.width < 3 || r.height < 3 || +cs(c).opacity < 0.05; }
    if (el.hasAttribute('onclick')) return true;
    return st.cursor === 'pointer' && !!el.parentElement && cs(el.parentElement).cursor !== 'pointer';
  };
  const hits = (el, x, y) => {
    const root = el.getRootNode(); const top = (root.elementFromPoint ? root : document).elementFromPoint(x, y);
    if (!top) return null;
    return top === el || el.contains(top) || top.contains(el) && top.tagName !== 'BODY' && top.tagName !== 'HTML' && interactive(top, cs(top)) || (el.labels && [...el.labels].some(l => l.contains(top))) || (el.tagName === 'LABEL' && el.control === top) || (el.tagName === 'A' && el.href && (top.closest('a[href]') || {}).href === el.href) ? true : top;  // cards often lay an empty link to the same page over the title
  };
  const kind = el => {
    const r = el.getAttribute('role'), t = el.tagName;
    if (t === 'LABEL' && el.control) return kind(el.control);
    if (t === 'A') return 'link'; if (t === 'SELECT') return 'dropdown'; if (t === 'TEXTAREA' || (el.isContentEditable && t !== 'INPUT')) return 'text box';
    if (t === 'INPUT') return ({ checkbox: 'checkbox', radio: 'option', submit: 'button', button: 'button', reset: 'button', image: 'button', file: 'file picker', range: 'slider', date: 'date field', search: 'search box' })[el.type] || (searchy(el) ? 'search box' : 'field');
    return r && r !== 'textbox' ? r : r === 'textbox' ? 'field' : 'button';
  };
  const slides = el => el.type === 'range' && el.tagName === 'INPUT' || el.getAttribute('role') === 'slider';
  const slideText = el => el.getAttribute('aria-valuetext') || (el.tagName === 'INPUT' ? el.value : el.getAttribute('aria-valuenow')) || '';
  const line = el => {
    let s = `${kind(el)} "${name(el)}"`;
    if (isText(el)) s += secret(el) ? ' [private: only the user can fill this]' : ` value="${clean(el.isContentEditable ? el.innerText : el.value, 60)}"`;
    if (el.getAttribute('role') === 'combobox' && !isText(el) && el.tagName !== 'SELECT' && clean(el.innerText) !== name(el)) s += ` value="${clean(el.innerText, 60)}"`;
    if (slides(el)) s += ` value="${clean(slideText(el), 40)}" (set it with type)`;
    if (el.type === 'date') s += ' (YYYY-MM-DD)';
    if (el.tagName === 'SELECT') { const o = [...el.options]; s += ` chosen="${clean((o[el.selectedIndex] || {}).text, 40)}" choices: ${o.slice(0, 14).map(x => clean(x.text, 30)).join(' | ')}${o.length > 14 ? ` | …${o.length - 14} more` : ''}`; }
    const c = el.type === 'checkbox' || el.type === 'radio' ? el.checked : ({ true: true, false: false })[el.getAttribute('aria-checked') || el.getAttribute('aria-selected') || (el.control ? String(el.control.checked) : '')];
    if (c !== undefined) s += c ? ' [selected]' : '';
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') s += ' [disabled]';
    const x = el.getAttribute('aria-expanded'); if (x === 'true') s += ' [open]';
    return s;
  };
  const within = (n, box) => { for (; n; n = n.parentNode || n.host) if (n === box) return true; return false; };
  // The window that lies over an item, such as "Advanced mode" over the menu of YouTube Studio: large, and apart from the page below it.
  const lid = (el, x, y) => {
    let t = document.elementFromPoint(x, y); while (t && t.shadowRoot) { const d = t.shadowRoot.elementFromPoint(x, y); if (!d || d === t) break; t = d; }
    for (; t && t !== document.body && t !== document.documentElement; t = t.parentElement || t.getRootNode().host) {
      if (within(el, t)) return null;
      const r = t.getBoundingClientRect();
      if (r.width * r.height > innerWidth * innerHeight * 0.45 && (cs(t).position === 'fixed' || t.matches('dialog,[role=dialog],[aria-modal=true]'))) return t;
    }
    return null;
  };
  globalThis.__er = {
    snap({ below = 0.8, cap = 9000 } = {}) {
      const H = innerHeight, W = innerWidth, max = H * (1 + below), out = []; let size = 0, cut = false, covered = 0, open = 0;
      let buf = '', at = null; const lids = new Map(), nodes = [];
      const push = (s, id) => { if (cut) return; if (size + s.length > cap) { cut = true; return; } size += s.length; out.push([id || 0, s]); nodes.push(at); };
      const flush = () => { const t = clean(buf, 220); buf = ''; if (t && /[\p{L}\p{N}]/u.test(t)) push(t); };
      const walk = (n, inside) => {
        if (cut) return;
        if (n.nodeType === 3) { if (!inside && n.data.trim()) { const r = document.createRange(); r.selectNodeContents(n); const b = r.getBoundingClientRect(); if (b.width > 1 && b.bottom > -20 && b.top < max && b.right > 0 && b.left < W) { buf += n.data + ' '; at = n; } } return; }
        if (n.nodeType !== 1 || SKIP.has(n.tagName)) return;
        const st = cs(n); if (st.display === 'none' || +st.opacity < 0.05 && !['INPUT', 'SELECT'].includes(n.tagName)) return;
        const block = !st.display.startsWith('inline') && st.display !== 'contents'; if (block && !inside) flush();
        const r = n.getBoundingClientRect(), seen = st.visibility === 'visible' && r.width > 2 && r.height > 2 && r.bottom > -20 && r.top < max && r.right > 0 && r.left < W;
        let now = inside;
        if (interactive(n, st)) {
          const own = !inside || ['BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'A'].includes(n.tagName);
          if (own && seen && +st.opacity >= 0.05) {
            const nm = name(n);
            if (nm || isText(n) || n.tagName === 'SELECT' || n.tagName === 'INPUT') {
              flush(); let s = line(n);
              const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
              if (cy > 0 && cy < H && cx > 0 && cx < W) { if (hits(n, cx, cy) !== true) { s += ' (covered)'; covered++; const l = lid(n, cx, cy); if (l) lids.set(l, (lids.get(l) || 0) + 1); } else open++; }
              at = n; push(s, idOf(n));
            }
          }
          if (seen) now = true;
        }
        if (!inside && seen && (n.tagName === 'TR' || n.getAttribute('role') === 'row')) {  // a table row reads better, and is compared better, as one line
          const cells = [...n.children].map(c => clean(c.innerText, 60)), full = cells.filter(Boolean).length;
          if (full > 2 && !n.querySelector('table') && [...n.children].every(c => (c.innerText || '').length < 160)) {
            flush(); at = n; push(cells.map(c => c || '-').join(' | ').slice(0, 300));
            for (const e of n.querySelectorAll('a[href],button,input,select,textarea,[role=button],[role=link],[role=checkbox]')) walk(e, true);
            return;
          }
        }
        if (/^H[1-4]$/.test(n.tagName) && !now && seen) { at = n; push('# ' + clean(n.innerText, 120)); now = !n.querySelector('a[href],button'); }
        const kids = n.shadowRoot ? [...n.shadowRoot.childNodes, ...n.childNodes] : n.childNodes;
        for (const k of kids) walk(k, now && !(n.tagName === 'LABEL' && !n.control));
        if (block && !inside) flush();
      };
      if (document.body) walk(document.body, false); flush();
      const [over, times] = [...lids].sort((a, b) => b[1] - a[1])[0] || [null, 0], popup = covered > 2 && covered >= open || times > 2;
      let lines = popup ? out.filter(([i, s]) => !s.endsWith('(covered)')) : out;
      if (times > 2 && out.filter(([i, s], k) => i && !s.endsWith('(covered)') && within(nodes[k], over)).length > 2)  // the window has things of its own: only those can be used now
        lines = [[0, '[A window lies over the page. Only what is in it is listed. Its close button, or do=back, leads back to the page]'], ...out.filter(([i, s], k) => within(nodes[k], over) && !s.endsWith('(covered)'))];
      const now = new Set(lines.map(l => l[1])), fresh = lines.map(l => S.prev.size && !S.prev.has(l[1]) ? 1 : 0); S.prev = now;
      const se = document.scrollingElement || document.documentElement || { scrollTop: 0, scrollHeight: 0 };  // a page that is only just arriving has neither
      return { lines, fresh, popup, cut, title: clean(document.title, 100), url: location.href, y: Math.round(se.scrollTop), height: se.scrollHeight, view: H, ...this.meta() };
    },
    // The main list on the page, one entry per item, in order. A video or a product is several lines in snap(), which small models count as several items.
    results() {
      let best = [], score = 0;
      // "Frequently bought together" on a product page is a list too, but never the one that is meant by "open the cheapest one"
      const SIDE = /bought together|customers (?:who|also)|also (?:bought|viewed|liked?)|you (?:may|might) (?:also )?(?:like|be interested)|(?:similar|related) (?:items|products|to)|products related|recently viewed|compare with similar|^sponsored|inspired by your|more (?:items )?to (?:explore|consider)/i;
      const HEADS = 'h1,h2,h3,h4,[role=heading]', aside = (p, set) => {
        if (set.some(k => { const h = k.matches(HEADS) ? k : k.querySelector(HEADS); return h && SIDE.test(clean(h.innerText, 80)); })) return true;
        for (let n = p, i = 0; n && n !== document.body && i < 6; n = n.parentElement, i++) {
          const h = [...n.querySelectorAll(HEADS)].filter(h => !set.some(k => k.contains(h)) && h.compareDocumentPosition(set[0]) & Node.DOCUMENT_POSITION_FOLLOWING && clean(h.innerText, 80)).pop();
          if (h) return SIDE.test(clean(h.innerText, 80));
        }
        return false;
      };
      const ok = k => { const r = k.getBoundingClientRect(); return r.width >= 120 && r.height >= 28 && cs(k).visibility === 'visible' && k.querySelector('a[href]'); };
      const scan = root => { for (const p of root.querySelectorAll('*')) {
        if (p.shadowRoot) scan(p.shadowRoot);
        if (p.children.length < 3 || p.closest('[id*=comment i],[class*=comment i],nav,header,footer,aside,[role=navigation],[role=banner],[role=contentinfo]')) continue;
        const sets = new Map();
        for (const k of p.children) { const key = k.tagName + (k.tagName.includes('-') ? '' : ' ' + (k.classList[0] || '')); if (!sets.has(key)) sets.set(key, []); sets.get(key).push(k); }
        for (const set of sets.values()) { if (set.length < 3) continue; const good = set.filter(ok); if (good.length < 3) continue;
          const area = good.reduce((s, k) => { const r = k.getBoundingClientRect(); return s + Math.min(r.width * r.height, 160000); }, 0); if (area > score && !aside(p, good)) { score = area; best = good; } }
      } };
      const known = [...document.querySelectorAll('li.b_algo,article[data-testid=result],.snippet[data-type=web],ytd-search ytd-video-renderer')].filter(ok);  // search engines put boxes of their own above the results
      if (/(^|\.)google\./.test(location.hostname)) for (const h of document.querySelectorAll('#search a[href] h3')) {  // Google's own names change all the time, but a result is always a heading inside a link
        let k = h; while (k.parentElement && k.parentElement.id !== 'search' && k.parentElement.querySelectorAll('a[href] h3').length < 2) k = k.parentElement;
        if (ok(k) && !known.includes(k)) known.push(k);
      }
      if (known.length > 2) best = known; else scan(document);
      // Shops put three or four products in a row. Such a row is no item: its first price and its longest name belong to different products.
      const page = a => { const u = new URL(a.href, location.href); return u.pathname + (u.searchParams.get('v') || ''); }, linksOf = k => [...(k.matches('a[href]') ? [k] : []), ...k.querySelectorAll('a[href]')];
      const cells = k => {
        const inside = p => [...p.children].filter(c => { const r = c.getBoundingClientRect(); return r.width >= 90 && r.height >= 28 && linksOf(c).length; });
        let c = inside(k); for (let i = 0; i < 5 && c.length === 1; i++) c = inside(c[0]);
        if (c.length < 2) return null;
        const rs = c.map(x => x.getBoundingClientRect()), ws = rs.map(r => r.width), seen = new Set();
        if (rs.some(r => r.height < 80 || Math.abs(r.top - rs[0].top) > 14) || Math.min(...ws) < Math.max(...ws) * .75 || c.some(x => clean(x.innerText, 40).length < 15)) return null;
        for (const x of c) { const mine = new Set(linksOf(x).map(page)); for (const m of mine) if (seen.has(m)) return null; mine.forEach(m => seen.add(m)); }
        return c;
      };
      const rowText = k => {
        let all = clean(k.innerText, 1500);
        for (const e of k.querySelectorAll('s,del,strike,span,div,p')) if (e.textContent.trim().length < 20 && /\d/.test(e.textContent) && cs(e).textDecorationLine.includes('line-through')) all = all.replace(clean(e.innerText, 20) || '\n', ' ');  // the old price
        const short = clean(all, 260), at = all.search(/(?:[₹$€£]|\bRs\.?|\bINR)\s?\d/);
        const stars = (all.slice(180, at < 0 ? 0 : at).match(/\b[1-5](?:\.\d)? out of 5(?: stars)?\W{0,3}\(?[\d.,]*\d ?k?\)?/i) || [''])[0];
        return at > 240 && all.length > 260 ? clean(all.slice(0, 200), 200) + ' … ' + (stars && stars + ' ') + clean(all.slice(at, at + 60), 60) : short;  // a long name must not cost the price, nor what buyers think
      };
      if (known.length <= 2 && best.filter(cells).length > best.length * .5) best = best.flatMap(k => cells(k) || [k]);
      return best.slice(0, 24).map(k => {
        const links = linksOf(k).filter(a => { const r = a.getBoundingClientRect(); return r.width > 2 && r.height > 2; }), hs = [...k.querySelectorAll(HEADS)], h = hs.find(h => h.querySelector('a[href]') || h.closest('a[href]')) || hs[0];
        const maker = h && h !== hs[0] && hs[0].compareDocumentPosition(h) & Node.DOCUMENT_POSITION_FOLLOWING ? clean(hs[0].innerText, 30) : '';  // Amazon writes the maker in a heading of its own above the name
        const full = h ? clean(h.innerText, 120) : '', called = maker && maker.length < 25 && !full.toLowerCase().startsWith(maker.toLowerCase()) ? clean(maker + ' ' + full, 120) : full;
        const a = h && (h.querySelector('a[href]') || h.closest('a[href]')) || links.sort((x, y) => name(y).length - name(x).length)[0]; return a && [idOf(a), h ? called || clean(name(a), 120) : clean(a.innerText || name(a), 160), rowText(k), a.href];
      }).filter(x => x && x[1]);
    },
    async media(wish, by = 0) {
      const all = [...document.querySelectorAll('video,audio')].filter(m => m.currentSrc || m.src || m.querySelector('source')), size = m => { const r = m.getBoundingClientRect(); return r.width * r.height + (m.paused ? 0 : 1e7); };
      const m = all.sort((a, b) => size(b) - size(a))[0];
      if (!m) return null;
      try {
        if (wish === 'pause') m.pause(); else if (wish === 'play') await m.play(); else if (wish === 'mute') m.muted = true; else if (wish === 'unmute') m.muted = false;
        else if (wish === 'louder') { m.muted = false; m.volume = Math.min(1, m.volume + .25); } else if (wish === 'quieter') m.volume = Math.max(0, m.volume - .25);
        else if (wish === 'next') {
          const box = m.closest('.html5-video-player'), b = [...document.querySelectorAll('.ytp-next-button,[data-testid="control-button-skip-forward"],button[aria-label^="next" i],button[title^="next" i],[role=button][aria-label^="next" i]')]
            .find(b => !b.disabled && b.getAttribute('aria-disabled') !== 'true' && !/page|slide|image|photo/i.test(b.getAttribute('aria-label') || b.title || '') && (!box || box.contains(b)));  // YouTube keeps a hidden player for its previews
          if (!b) return { failed: true };
          b.click();
        }
        else if (['to', 'by', 'speed', 'faster'].includes(wish)) {
          if (document.querySelector('.ad-showing')) return { advert: true };
          if (wish === 'speed') m.playbackRate = Math.min(4, Math.max(.25, by)); else if (wish === 'faster') m.playbackRate = Math.min(4, Math.max(.25, m.playbackRate + by));
          else { const end = isFinite(m.duration) ? m.duration : Infinity, to = wish === 'to' ? by : m.currentTime + by; if (to > end) return { past: true, end }; m.currentTime = Math.max(0, to); }
        }
      } catch { return { failed: true }; }
      return { paused: m.paused, muted: m.muted, volume: Math.round(m.volume * 100), at: Math.round(m.currentTime), end: isFinite(m.duration) ? Math.round(m.duration) : 0, rate: m.playbackRate };
    },
    order(label) {
      const rx = new RegExp(label, 'i');
      for (const s of document.querySelectorAll('select')) {
        if (!/sort|order/i.test([s.name, s.id, s.className, s.getAttribute('aria-label'), s.parentElement && s.parentElement.innerText].join(' ').slice(0, 300))) continue;
        const o = [...s.options].find(o => rx.test(o.text) && !o.disabled);
        if (!o) continue;
        s.value = o.value; for (const t of ['input', 'change']) s.dispatchEvent(new Event(t, { bubbles: true }));
        return clean(o.text, 60);
      }
      return '';
    },
    // "The 20 best places": the headings of an article, each with the start of the text under it.
    heads(limit) {
      const out = []; let h = '';
      for (const e of document.querySelectorAll('h2,h3,h4,p')) {
        if (e.closest('nav,header,footer,aside,form,[role=navigation],[role=dialog]') || !e.getClientRects().length) continue;
        const t = clean(e.innerText, e.tagName === 'P' ? 260 : 90);
        if (e.tagName !== 'P') h = t; else if (h && t.length > 50) { out.push([h, t]); h = ''; }
      }
      return out.length < 5 ? [] : out.slice(0, limit);
    },
    // A ready answer that the website's own AI wrote: above the search results, or a summary of what customers say
    ai() {
      const MARK = /^(?:ai[- ]?(?:overviews?|answers?|summary|generated(?: (?:answer|summary|overview))?)|copilot(?: (?:search|answer))?|answer(?:ed)? (?:by|from|with) (?:ai|copilot)|generated (?:by|with) ai|(?:ai[- ])?generated from (?:the text of )?customer reviews.{0,40}|(?:what )?customers (?:say|are saying)|(?:ai[- ](?:generated )?)?(?:customer )?reviews? summary(?: by ai)?|summary of (?:the )?(?:customer )?reviews)[.:]?$/i;
      const ASK = /^ask (?:a |an? ai )?follow[- ]?up/i, NOISE = /^(?:(?:show|see|read|learn|view) (?:more|less|all)|select to learn more|ask (?:a )?follow[- ]?up.*|copy|share|export|like|dislike|helpful|report|good response|bad response|sources?|feedback|\+?\d+|dive deeper.*|(?:ai|generative ai|results?|answers?)\b.{0,60}\b(?:mistakes|experimental|incorrect|inaccurate|ai[- ]generated)\b.*)$/i;
      const got = [], w = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT), marks = [];
      for (let n; (n = w.nextNode()) && marks.length < 12;) { const t = n.data.trim(); if (t.length < 90 && MARK.test(t) && n.parentElement && !SKIP.has(n.parentElement.tagName)) marks.push([n.parentElement, t]); }
      for (const e of document.querySelectorAll('textarea,input,[contenteditable=true]')) if (ASK.test(e.getAttribute('placeholder') || e.getAttribute('aria-label') || '')) marks.push([e, '']);
      for (const [m, t] of marks) {
        let p = m; while (p && p !== document.body && (p.innerText || '').trim().length < t.length + 90) p = p.parentElement;
        if (!p || p === document.body || p === document.documentElement || !p.getClientRects().length || cs(p).visibility !== 'visible' || p.innerText.length > 5000 || p.querySelectorAll('h2 a[href],h3 a[href],a[href] h3').length > 3) continue;
        const text = p.innerText.split('\n').map(l => l.replace(/\s+/g, ' ').replace(/^\s*(?:show|see|read|learn) more(?=[A-Z\s]|$)/i, '').replace(/(?:generative )?AI(?:[- ]generated)? (?:responses?|answers?|content|results?|is|can|may)\b.{0,60}\b(?:mistakes|experimental|incorrect|inaccurate|wrong)\b.*$/i, '').trim()).filter(l => l && !MARK.test(l) && !NOISE.test(l)).join('\n').slice(0, 2500);
        if (text.length > 60) got.push({ p, kind: /customer|review/i.test(t) ? 'reviews' : 'answer', text });
      }
      return got.filter((g, i) => !got.some((o, k) => k !== i && o.p.contains(g.p) && (o.p !== g.p || k < i))).map(({ kind, text }) => ({ kind, text })).slice(0, 3);
    },
    // A box over the page: "Log in to continue", "Allow notifications?". What does it say, and which button closes it?
    nag() {
      for (const e of document.querySelectorAll('#credential_picker_container,#credential_picker_iframe')) e.style.display = 'none';  // Google's own sign-in card in the corner
      const W = innerWidth, H = innerHeight, all = new Set(), vis = e => { const r = e.getBoundingClientRect(), s = cs(e); return r.width > 2 && r.height > 2 && r.bottom > 0 && r.top < H && s.visibility === 'visible' && +s.opacity > 0.05; };
      for (const e of document.querySelectorAll('dialog[open],[role=dialog],[role=alertdialog],[aria-modal=true]')) if (vis(e)) all.add(e);
      for (const [x, y] of [[.5, .5], [.5, .3], [.5, .9], [.9, .9], [.1, .9], [.5, .1], [.9, .15]])
        for (let e = document.elementFromPoint(W * x, H * y); e && e !== document.body && e !== document.documentElement; e = e.parentElement) if (cs(e).position === 'fixed') { all.add(e); break; }
      const box = [...all].filter(e => { const r = e.getBoundingClientRect(), n = clean(e.innerText, 1200).length; return r.width * r.height > W * H * .03 && n > 8 && n < 1100 && !e.matches('nav,header') && !e.querySelector('main,nav'); })
        .sort((a, b) => clean(b.innerText, 1200).length - clean(a.innerText, 1200).length)[0];
      if (!box) return null;
      const NO = /^(?:not now|no|no,? thanks?|no,? thank you|maybe later|later|(?:remind|ask) me later|i['’]?ll do (?:this|it) later|skip(?: (?:for now|this|sign ?-?in|log ?-?in|login|step))?|don['’]?t allow|do not allow|block|deny|never|dismiss|stay signed out|continue (?:without\b.*|as (?:a )?guest|(?:on|in|with) (?:the )?(?:web|browser|mobile web|website).*)|close(?: (?:this|the|dialog|modal|pop-?up|window|banner|message|sign-?in|login|button|overlay|ad))*|cancel|×|✕|✖|✗|╳|⨯|x)$/i;
      const own = e => clean(e.getAttribute('aria-label') || e.getAttribute('title') || e.innerText || e.value || '', 60), b = box.getBoundingClientRect(), small = r => r.width <= 70 && r.height <= 70;
      const can = [...box.querySelectorAll('button,[role=button],a,span,div,svg,i,img,input[type=button]')].filter(e => vis(e) && !(e.tagName === 'A' && /^https?:/.test(e.getAttribute('href') || '') && new URL(e.href).pathname !== location.pathname && !/^(?:continue|skip)/i.test(own(e))));
      const say = can.filter(e => NO.test(own(e))).sort((x, y) => x.querySelectorAll('*').length - y.querySelectorAll('*').length)[0];
      const mark = e => /(?:^|[\s_-])(?:close|dismiss|cross)(?:$|[\s_-]|btn|icon|button)|closebtn|btnclose/i.test([e.id, e.getAttribute('class'), e.getAttribute('data-testid'), e.getAttribute('alt')].filter(Boolean).join(' '));
      const icon = !say && can.filter(e => { const r = e.getBoundingClientRect(); return !own(e) && small(r) && mark(e); })[0];
      const corner = !say && !icon && can.filter(e => { const r = e.getBoundingClientRect(); return !own(e) && small(r) && r.width > 8 && cs(e).cursor === 'pointer' && r.top - b.top < 90 && b.right - r.right < 90 && b.width < W * .98; })[0];
      const el = say || icon || corner, go = el && (el.closest('button,[role=button]') || el);
      return { text: clean(box.innerText, 700), id: go && box.contains(go) ? idOf(go) : go ? idOf(el) : 0, label: go ? own(go) : '', form: !!box.querySelector('input[type=password],input[type=email],input[type=tel],input[autocomplete=username]') };
    },
    meta() {
      const all = [...document.querySelectorAll('input')].filter(e => e.offsetParent);
      const frames = [...document.querySelectorAll('iframe')].filter(f => f.offsetWidth > 60 && f.offsetHeight > 24 && f.src).map(f => { try { return new URL(f.src).hostname; } catch { return ''; } });
      const src = [...document.querySelectorAll('iframe')].filter(f => f.offsetWidth > 200 && f.offsetHeight > 60).map(f => f.src).join(' ');
      const body = (document.body && document.body.innerText) || '', big = [...document.querySelectorAll('iframe')].some(f => f.offsetWidth > 250 && f.offsetHeight > 250 && cs(f).visibility === 'visible' && /recaptcha\/(api2|enterprise)\/bframe|hcaptcha\.com.*challenge|arkoselabs/.test(f.src));
      const wall = body.length < 3000 && /verify (that )?you(’|'| a)re (a )?human|unusual traffic from your|are you a robot|complete the security check|checking your browser|(confirm|verify|verifying|check|checking|prove)( that)? you(’|'| a)re (not a (ro)?bot|(a )?human|a (real )?person)|switch to (a )?(traditional |visual |audio )?captcha|press (and|&) hold|review the security of your connection|performing security verification|verif(y|ies|ying) (that )?you are not a (ro)?bot|uses a security service to protect (itself|against)/i.test(body) || body.length < 1500 && /^\s*(just a moment|attention required|one moment, please|security check(point)?)\b/i.test(document.title) || /confirm this (search|request) was made by a human|solve the challenge below to continue/i.test(body);
      return { card: all.some(card) || frames.some(h => PAYHOST.test(h)), password: all.some(e => e.type === 'password'), pay: frames.filter(h => PAYHOST.test(h)),
        captcha: big || wall ? 'wall' : /recaptcha\/(api2|enterprise)\/anchor|hcaptcha\.com|challenges\.cloudflare\.com/.test(src) ? 'box' : '' };
    },
    // The sign-in form of this frame. A form with two passwords or a new one is for signing up, and gets nothing.
    login() {
      const seen = e => { const b = e.getBoundingClientRect(), s = cs(e); return b.width > 20 && b.height > 6 && s.visibility !== 'hidden' && !e.disabled && !e.readOnly; };
      const all = [...document.querySelectorAll('input')].filter(seen), pw = all.filter(e => e.type === 'password'), text = all.filter(e => ['text', 'email', 'tel'].includes(e.type) && !searchy(e));
      const who = e => /user|e ?mail|login|sign ?in|phone|mobile|account|identifier|customer|member|\bid\b/.test(hintText(e)), first = pw[0] || text.find(who), f = first && first.form;
      const near = f ? [...f.querySelectorAll('button,input[type=submit],[role=button]')].map(name).join(' ') : '', words = near + ' ' + document.title + ' ' + [...document.querySelectorAll('h1,h2')].map(h => h.innerText).join(' ') + ' ' + location.pathname;
      const up = /sign ?up|register|create (an |your )?account|join/i.test(near) && !/log ?in|sign ?in/i.test(near);
      let user = null;
      if (pw.length) { const before = text.filter(e => (!f || e.form === f) && pw[0].compareDocumentPosition(e) & 2); user = before.filter(who).pop() || before.pop() || null; }
      else if (/log ?-?in|sign ?-?in|auth/i.test(words)) user = text.find(who) || null;
      return { host: location.host, safe: location.protocol === 'https:', user: user ? idOf(user) : 0, pass: pw[0] ? idOf(pw[0]) : 0, many: up || pw.length > 1 || pw.some(e => /new-password/.test(e.getAttribute('autocomplete') || '')) };
    },
    // Checks the address and fills the field in one go, so the page cannot change in between.
    putLogin(id, v, host, pass) {
      const el = S.byId.get(id); if (!el || !el.isConnected || location.host !== host || (pass && el.type !== 'password')) return false;
      el.focus(); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
      for (const t of ['input', 'change']) el.dispatchEvent(new Event(t, { bubbles: true })); return true;
    },
    // How much text there is, and whether something is still being written, as on AI chat sites.
    writing() { return [document.body ? document.body.innerText.length : 0, [...document.querySelectorAll('button,[role=button]')].some(b => /^(stop|cancel)( (response|generating|streaming|answer\w*|generation))?$/i.test(name(b)) && b.offsetParent)]; },
    info(id) {
      const el = S.byId.get(id); if (!el || !el.isConnected) return null;
      const t = el.tagName;
      return { tag: t.toLowerCase(), host: location.hostname, kind: kind(el), name: name(el), text: clean(el.innerText, 300), label: label(el), title: el.title || '', alt: clean(alt(el)), value: t === 'INPUT' && ['submit', 'button', 'reset'].includes(el.type) ? el.value : '',
        href: t === 'A' ? el.href : ((el.closest('a[href]') || {}).href || ''), submit: (t === 'BUTTON' && el.type === 'submit' && !!el.form) || (t === 'INPUT' && ['submit', 'image'].includes(el.type)),
        editable: isText(el), disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true', secret: secret(el), personal: personal(el), search: isText(el) && searchy(el), freetext: freeText(el), robot: robot(el) || (!isText(el) && el.tagName !== 'A' && this.meta().captcha === 'wall'), form: form(el) };
    },
    active() { let el = document.activeElement; while (el && el.shadowRoot && el.shadowRoot.activeElement) el = el.shadowRoot.activeElement; if (!el || el === document.body || el.tagName === 'IFRAME') return null; const id = idOf(el); return { id, ...this.info(id) }; },
    point(id) {
      let el = S.byId.get(id); if (!el || !el.isConnected) return { gone: true };
      let r = el.getBoundingClientRect(); if (r.top < 60 || r.bottom > innerHeight - 60) { el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }); }
      r = [...el.getClientRects()].find(q => q.width > 1 && q.height > 1) || el.getBoundingClientRect();
      let top = null;
      for (const [fx, fy] of [[.5, .5], [.2, .5], [.8, .5], [.5, .2], [.5, .8]]) { const x = r.left + r.width * fx, y = r.top + r.height * fy; const h = hits(el, x, y); if (h === true) return { x, y }; top = h || top; }
      return { x: r.left + r.width / 2, y: r.top + r.height / 2, away: !top && (r.bottom <= 0 || r.top + r.height / 2 < 0), covered: top ? clean(name(top) || top.innerText || top.tagName, 60) : 'something' };
    },
    top() { scrollTo(0, 0); return true; },
    choose(id, want) {
      const el = S.byId.get(id); if (!el || !el.isConnected) return { gone: true };
      if (el.tagName !== 'SELECT') return { notSelect: true };
      const w = want.trim().toLowerCase(), o = [...el.options].filter(x => !x.disabled);
      const m = o.find(x => x.text.trim().toLowerCase() === w || x.value.toLowerCase() === w) || o.find(x => x.text.toLowerCase().includes(w)) || o.find(x => x.text.trim() && w.includes(x.text.trim().toLowerCase()));
      if (!m) return { options: o.map(x => clean(x.text, 40)).slice(0, 40) };
      el.value = m.value; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return { chosen: clean(m.text, 60) };
    },
    setDate(id, v) { const el = S.byId.get(id); if (!el) return false; el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return el.value === v; },
    slider(id, set) {  // set: only for a plain slider, whose text is its value
      const el = S.byId.get(id); if (!el || !el.isConnected) return null;
      const own = el.tagName === 'INPUT', said = el.getAttribute('aria-valuetext');
      if (set !== undefined && own) { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, String(set)); for (const t of ['input', 'change']) el.dispatchEvent(new Event(t, { bubbles: true })); }
      else if (document.activeElement !== el) el.focus({ preventScroll: true });
      return { text: slideText(el), plain: own && (!said || said === el.value), min: own ? el.min || '0' : el.getAttribute('aria-valuemin'), max: own ? el.max || '100' : el.getAttribute('aria-valuemax') };
    },
    value(id) { const el = S.byId.get(id); return el ? (el.isContentEditable ? el.innerText : el.value) : null; },
    text(n = 7000) { const m = [...document.querySelectorAll('main,article,[role=main]')].map(e => e.innerText).sort((a, b) => b.length - a.length)[0]; const t = m && m.length > 400 ? m : document.body ? document.body.innerText : ''; return t.replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').slice(0, n); },
    at(x, y) { let el = document.elementFromPoint(x, y); while (el && !interactive(el, cs(el))) el = el.parentElement; return el ? { kind: kind(el), name: name(el), secret: secret(el) } : null; },
    quiet(ms, max) { return new Promise(res => { let t = setTimeout(done, ms); const end = setTimeout(done, max); const o = new MutationObserver(() => { clearTimeout(t); t = setTimeout(done, ms); }); function done() { clearTimeout(t); clearTimeout(end); o.disconnect(); res(true); } o.observe(document, { subtree: true, childList: true, attributes: true, characterData: true }); }); },
  };
})()
