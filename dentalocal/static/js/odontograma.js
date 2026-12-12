/* Odontograma interactivo (notación FDI). Sin dependencias externas. */
(function () {
  const cont = document.getElementById('odontograma');
  if (!cont) return;
  const dataEl = document.getElementById('odonto-data');
  let registros = dataEl ? JSON.parse(dataEl.textContent) : [];
  const editable = cont.dataset.editable === '1';
  const url = cont.dataset.url;
  const csrf = (document.querySelector('meta[name=csrf-token]') || {}).content;

  const NOMBRES = {
    caries: 'Caries', obturado: 'Obturado', sellante: 'Sellante', fractura: 'Fractura',
    ausente: 'Ausente', extraccion: 'Extracción indicada', corona: 'Corona',
    endodoncia: 'Endodoncia', implante: 'Implante',
  };
  const CARAS = { O: 'oclusal', V: 'vestibular', L: 'lingual/palatino', M: 'mesial', D: 'distal' };

  const PERM = {
    sup: [[18, 17, 16, 15, 14, 13, 12, 11], [21, 22, 23, 24, 25, 26, 27, 28]],
    inf: [[48, 47, 46, 45, 44, 43, 42, 41], [31, 32, 33, 34, 35, 36, 37, 38]],
  };
  const TEMP = {
    sup: [[55, 54, 53, 52, 51], [61, 62, 63, 64, 65]],
    inf: [[85, 84, 83, 82, 81], [71, 72, 73, 74, 75]],
  };

  let herramienta = { estado: 'caries', tipo: 'cara' };
  const chkTemp = document.getElementById('odonto-temporales');
  // mostrar temporales automáticamente si hay registros en ellos
  let mostrarTemp = registros.some(r => r.diente >= 51);
  if (chkTemp) {
    chkTemp.checked = mostrarTemp;
    chkTemp.addEventListener('change', () => { mostrarTemp = chkTemp.checked; render(); });
  }

  document.querySelectorAll('#odonto-tools .tool').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#odonto-tools .tool').forEach(b => b.classList.remove('on'));
      btn.classList.add('on');
      herramienta = { estado: btn.dataset.estado, tipo: btn.dataset.tipo };
      cont.dataset.tool = herramienta.tipo;
    });
  });

  function estadoDe(diente, cara) {
    const r = registros.find(x => x.diente === diente && x.cara === cara);
    return r ? r.estado : '';
  }

  // Posición visual de cada cara según el cuadrante
  function mapaCaras(d) {
    const cuad = Math.floor(d / 10);
    const superior = [1, 2, 5, 6].includes(cuad);
    const derechaPaciente = [1, 4, 5, 8].includes(cuad); // se ve a la izquierda de la pantalla
    return {
      top: superior ? 'V' : 'L',
      bottom: superior ? 'L' : 'V',
      left: derechaPaciente ? 'D' : 'M',
      right: derechaPaciente ? 'M' : 'D',
    };
  }

  const NS = 'http://www.w3.org/2000/svg';
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function dibujarDiente(d, superior) {
    const wrap = document.createElement('div');
    wrap.className = 'diente' + (superior ? ' sup' : ' inf');
    const num = document.createElement('button');
    num.type = 'button';
    num.className = 'num';
    num.textContent = d;
    num.title = 'Diente ' + d + (editable ? ' — clic para estado del diente completo' : '');

    const svg = el('svg', { viewBox: '0 0 44 44', class: 'svg-diente' });
    const mc = mapaCaras(d);
    const polys = {
      top: '2,2 42,2 31,13 13,13',
      bottom: '13,31 31,31 42,42 2,42',
      left: '2,2 13,13 13,31 2,42',
      right: '42,2 42,42 31,31 31,13',
    };
    for (const pos in polys) {
      const cara = mc[pos];
      const est = estadoDe(d, cara);
      const p = el('polygon', { points: polys[pos], class: 'cara ' + (est || ''), 'data-cara': cara }, svg);
      el('title', {}, p).textContent = `${d} ${CARAS[cara]}${est ? ': ' + NOMBRES[est] : ''}`;
    }
    const estO = estadoDe(d, 'O');
    const c = el('rect', { x: 13, y: 13, width: 18, height: 18, class: 'cara ' + (estO || ''), 'data-cara': 'O' }, svg);
    el('title', {}, c).textContent = `${d} ${CARAS.O}${estO ? ': ' + NOMBRES[estO] : ''}`;

    // estado del diente completo
    const total = estadoDe(d, '');
    if (total) {
      wrap.classList.add('t-' + total);
      const g = el('g', { class: 'overlay ' + total }, svg);
      if (total === 'ausente' || total === 'extraccion') {
        el('line', { x1: 3, y1: 3, x2: 41, y2: 41 }, g);
        el('line', { x1: 41, y1: 3, x2: 3, y2: 41 }, g);
      } else if (total === 'corona') {
        el('circle', { cx: 22, cy: 22, r: 20.5 }, g);
      } else if (total === 'endodoncia') {
        el('line', { x1: 22, y1: superior ? -6 : 50, x2: 22, y2: 22 }, g);
        el('circle', { cx: 22, cy: 22, r: 3, class: 'fill' }, g);
      } else if (total === 'implante') {
        el('rect', { x: 1, y: 1, width: 42, height: 42 }, g);
        const t = el('text', { x: 22, y: 27, 'text-anchor': 'middle' }, g);
        t.textContent = 'IMP';
      }
    }

    if (editable) {
      svg.addEventListener('click', ev => {
        const cara = ev.target.dataset ? ev.target.dataset.cara : null;
        if (herramienta.tipo === 'diente') return aplicar(d, '', herramienta.estado);
        if (!cara) return;
        if (herramienta.tipo === 'borrar') return aplicar(d, cara, '');
        if (['ausente', 'implante'].includes(estadoDe(d, ''))) return; // sin caras
        aplicar(d, cara, herramienta.estado);
      });
      num.addEventListener('click', () => {
        if (herramienta.tipo === 'diente') aplicar(d, '', herramienta.estado);
        else if (herramienta.tipo === 'borrar') aplicar(d, '', '');
      });
    }

    if (superior) { wrap.appendChild(num); wrap.appendChild(svg); }
    else { wrap.appendChild(svg); wrap.appendChild(num); }
    return wrap;
  }

  function fila(cuadrantes, superior, clase) {
    const f = document.createElement('div');
    f.className = 'arcada ' + (clase || '');
    cuadrantes.forEach((lista, i) => {
      const q = document.createElement('div');
      q.className = 'cuadrante';
      lista.forEach(d => q.appendChild(dibujarDiente(d, superior)));
      f.appendChild(q);
      if (i === 0) { const s = document.createElement('div'); s.className = 'linea-media'; f.appendChild(s); }
    });
    return f;
  }

  function render() {
    cont.innerHTML = '';
    cont.appendChild(fila(PERM.sup, true));
    if (mostrarTemp) {
      cont.appendChild(fila(TEMP.sup, true, 'temporal'));
      cont.appendChild(fila(TEMP.inf, false, 'temporal'));
    }
    cont.appendChild(fila(PERM.inf, false));
    resumen();
  }

  function resumen() {
    const box = document.getElementById('odonto-resumen');
    if (!box) return;
    if (!registros.length) { box.innerHTML = '<p class="empty">Sin hallazgos registrados.</p>'; return; }
    const porDiente = {};
    registros.forEach(r => { (porDiente[r.diente] = porDiente[r.diente] || []).push(r); });
    const items = Object.keys(porDiente).map(Number).sort((a, b) => a - b).map(d => {
      const regs = porDiente[d];
      const grupos = {};
      regs.forEach(r => {
        const k = r.estado;
        (grupos[k] = grupos[k] || []).push(r.cara);
      });
      const txt = Object.entries(grupos).map(([est, caras]) => {
        const c = caras.filter(Boolean);
        return `<span class="tag ${est}">${NOMBRES[est]}${c.length ? ' (' + c.join(', ') + ')' : ''}</span>`;
      }).join(' ');
      return `<li><b>${d}</b> ${txt}</li>`;
    });
    box.innerHTML = '<h3>Hallazgos</h3><ul>' + items.join('') + '</ul>';
  }

  async function aplicar(diente, cara, estado) {
    // clic sobre el mismo estado = quitarlo
    if (estado && estadoDe(diente, cara) === estado) estado = '';
    try {
      const r = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({ diente, cara, estado }),
      });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const data = await r.json();
      registros = data.odonto;
      render();
    } catch (e) {
      alert('No se pudo guardar el cambio. Revisa la conexión con el servidor.\n' + e.message);
    }
  }

  cont.dataset.tool = herramienta.tipo;
  render();
})();
