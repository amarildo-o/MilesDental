/* Comportamientos generales de la interfaz. */
(function () {
  // Filas de tabla que funcionan como enlace
  document.querySelectorAll('tr[data-href]').forEach(tr => {
    tr.addEventListener('click', e => {
      if (e.target.closest('a, button, input, select, form')) return;
      window.location = tr.dataset.href;
    });
  });

  // Confirmación antes de enviar formularios peligrosos
  document.querySelectorAll('form[data-confirm]').forEach(f => {
    f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
  });

  // Pedir un dato antes de enviar (ej. motivo de anulación)
  document.querySelectorAll('form[data-prompt]').forEach(f => {
    f.addEventListener('submit', e => {
      const v = prompt(f.dataset.prompt);
      if (v === null) { e.preventDefault(); return; }
      f.querySelector(`[name="${f.dataset.promptField}"]`).value = v;
    });
  });

  // Mostrar/ocultar un bloque
  document.querySelectorAll('[data-toggle]').forEach(b => {
    b.addEventListener('click', () => {
      const t = document.getElementById(b.dataset.toggle);
      if (t) t.hidden = !t.hidden;
    });
  });

  // Ocultar avisos después de unos segundos
  document.querySelectorAll('.flash.ok').forEach(f => setTimeout(() => f.classList.add('fade'), 4000));

  // Buscador de pacientes con sugerencias
  document.querySelectorAll('[data-buscador]').forEach(box => {
    const q = box.querySelector('[data-q]');
    const id = box.querySelector('[data-id]');
    const sug = box.querySelector('[data-sug]');
    let timer, activo = -1, items = [];

    const pintar = () => {
      sug.innerHTML = '';
      items.forEach((p, i) => {
        const d = document.createElement('div');
        d.className = 'sug' + (i === activo ? ' on' : '');
        d.innerHTML = `<strong></strong><small></small>`;
        d.querySelector('strong').textContent = p.nombre;
        d.querySelector('small').textContent = p.telefono;
        d.addEventListener('mousedown', ev => { ev.preventDefault(); elegir(p); });
        sug.appendChild(d);
      });
      if (!items.length && q.value.trim().length >= 2) {
        sug.innerHTML = '<div class="sug muted">Sin resultados</div>';
      }
      sug.classList.toggle('open', sug.children.length > 0);
    };
    const elegir = p => {
      id.value = p.id; q.value = p.nombre; items = []; pintar();
      q.setCustomValidity('');
    };
    q.addEventListener('input', () => {
      id.value = '';
      q.setCustomValidity('Selecciona un paciente de la lista');
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const r = await fetch('/pacientes/buscar.json?q=' + encodeURIComponent(q.value));
        items = await r.json(); activo = -1; pintar();
      }, 200);
    });
    q.addEventListener('keydown', e => {
      if (!items.length) return;
      if (e.key === 'ArrowDown') { activo = (activo + 1) % items.length; pintar(); e.preventDefault(); }
      if (e.key === 'ArrowUp') { activo = (activo - 1 + items.length) % items.length; pintar(); e.preventDefault(); }
      if (e.key === 'Enter' && activo >= 0) { elegir(items[activo]); e.preventDefault(); }
    });
    q.addEventListener('blur', () => setTimeout(() => { sug.classList.remove('open'); }, 150));
    if (id.value) q.setCustomValidity('');
  });
})();
