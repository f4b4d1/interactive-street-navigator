// Zeichnet den gelben Vorwegweiser und die Abbiege-Symbole als SVG.

const escape = (text) => text.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
/** Kürzt wie echte Schilder: erst „Straße“ zu „Str.“, dann mit Auslassungspunkten. */
function shorten(text, max) {
  if (text.length > max) text = text.replace(/straße/g, 'str.').replace(/Straße/g, 'Str.');
  return text.length > max ? `${text.slice(0, max - 1).trim()}…` : text;
}

const ICONS = {
  start: 'M12 21V4M6 10l6-6 6 6', straight: 'M12 21V4M6 10l6-6 6 6',
  left: 'M17 21v-9H5M10 6.5 4.5 12l5.5 5.5', right: 'M7 21v-9h12M14 6.5l5.5 5.5-5.5 5.5',
  'slight-left': 'M15 21v-7L7 6M6.5 13V5.5H14', 'slight-right': 'M9 21v-7l8-8M17.5 13V5.5H10',
  back: 'M17 21V9.5a5 5 0 0 0-10 0V17M3 13l4 4 4-4',
  roundabout: 'M12 22v-5M12 17a5.5 5.5 0 1 0-4-1.7M16.5 8.5 21 4M16 4h5v5',
  goal: 'M6 22V3h12l-3 4.5 3 4.5H6',
};
export const icon = (name) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name] || ICONS.straight}"/></svg>`;

/** Vorwegweiser: zeigt die nächste Kreuzung so, wie sie wirklich aussieht. */
export function junctionSign(options, choice, meters) {
  const W = 340, H = 176, cx = W / 2, cy = 108, reach = 46;
  // Sehr spitze Abzweigungen werden flacher gezeichnet, sonst verschwinden sie hinter dem Mast
  const arms = options.map((option, i) => ({ ...option, i, angle: Math.max(-128, Math.min(128, option.angle)) })).filter((o) => o.direction !== 'back');
  const chosen = options[choice];
  const tip = (angle, r = reach) => [cx + Math.sin(angle * Math.PI / 180) * r, cy - Math.cos(angle * Math.PI / 180) * r];

  let lines = '', labels = '';
  for (const arm of [...arms].sort((a, b) => (a.i === choice) - (b.i === choice))) {
    const active = arm.i === choice, [x, y] = tip(arm.angle), a = arm.angle * Math.PI / 180;
    const wing = (side) => `${x - Math.sin(a + side) * 17},${y + Math.cos(a + side) * 17}`;
    lines += `<g stroke="#14161a" fill="none" stroke-linecap="round" stroke-linejoin="round" opacity="${active ? 1 : 0.36}">
      <path d="M${cx},${H - 18} L${cx},${cy} L${x},${y}" stroke-width="${active ? 11 : 7}"/>
      ${active ? `<path d="M${wing(0.62)} L${x},${y} L${wing(-0.62)}" stroke-width="9"/>` : ''}</g>`;
  }

  // Beschriftung: links, rechts und oben, ohne dass sich Namen überlappen
  const groups = { left: [], right: [], top: [] };
  for (const arm of arms) groups[Math.abs(arm.angle) < 28 ? 'top' : arm.angle < 0 ? 'left' : 'right'].push(arm);
  for (const [side, group] of Object.entries(groups)) {
    group.sort((a, b) => tip(a.angle)[1] - tip(b.angle)[1]);
    let last = -Infinity;
    group.forEach((arm, k) => {
      const name = arm.edge.name;
      if (!name) return;
      const [, y] = tip(arm.angle), active = arm.i === choice;
      // Bei schrägen Pfeilen steht der Name über der Spitze, sonst daneben
      const beside = Math.abs(arm.angle) > 72 && Math.abs(arm.angle) < 108;
      let ty = side === 'top' ? 33 + k * 19 : Math.min(Math.max(beside ? y + 5 : arm.angle > -72 && arm.angle < 72 ? y - 19 : y + 26, 54), H - 38);
      if (beside) ty = Math.max(ty - 16, last + 19);
      ty = Math.max(ty, last + 19); last = ty;
      const [x, anchor, max] = side === 'left' ? [16, 'start', 16] : side === 'right' ? [W - 16, 'end', 16] : [cx, 'middle', 30];
      labels += `<text x="${x}" y="${ty}" text-anchor="${anchor}" font-size="16" font-weight="${active ? 700 : 400}">${escape(shorten(name, max))}</text>`;
    });
  }
  const distance = meters > 15 ? `<text x="${W - 16}" y="${H - 16}" text-anchor="end" font-size="15">${distanceText(meters)}</text>` : '';
  const deadEnd = !arms.length ? `<path d="M${cx},${H - 18} V74" stroke="#14161a" stroke-width="11" stroke-linecap="round"/><path d="M${cx - 34},66 H${cx + 34}" stroke="#c1121c" stroke-width="14"/><text x="${cx}" y="38" text-anchor="middle" font-size="18" font-weight="700">Sackgasse</text>` : '';
  const spoken = arms.length ? `Nächste Kreuzung: ${chosen?.edge.name || 'geradeaus'}` : 'Sackgasse';
  return `<svg class="junction" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escape(spoken)}" font-family="inherit" fill="#14161a">
    <rect width="${W}" height="${H}" rx="13" fill="#f9bd12"/><rect x="4" y="4" width="${W - 8}" height="${H - 8}" rx="10" fill="none" stroke="#14161a" stroke-width="2.5"/>
    ${lines}${labels}${distance}${deadEnd}</svg>`;
}

export function turnSign(step, meters) {
  return `<div class="turn-sign">${icon(step.icon)}<div><strong>${distanceText(meters)}</strong><span>${escape(step.text)}</span></div></div>`;
}

export function distanceText(meters) {
  if (meters < 1000) return `${Math.max(0, Math.round(meters / 10) * 10)} m`;
  return `${(meters / 1000).toLocaleString('de-DE', { maximumFractionDigits: 1, minimumFractionDigits: 1 })} km`;
}

/** Höhenprofil einer Route als gefüllte Linie. Liefert auch die Beschriftung. */
export function heightProfile(points) {
  const heights = points.map((p) => p[1]), lo = Math.min(...heights), hi = Math.max(...heights);
  const range = Math.max(hi - lo, 20), length = points.at(-1)[0] || 1;
  const line = points.map(([d, h]) => `${(d / length * 300).toFixed(1)},${(58 - (h - lo) / range * 50).toFixed(1)}`).join(' ');
  return {
    svg: `<polygon points="0,64 ${line} 300,64" fill="rgba(249,189,18,.22)"/><polyline points="${line}" fill="none" stroke="#f9bd12" stroke-width="2" vector-effect="non-scaling-stroke"/>`,
    text: `Tiefster Punkt ${Math.round(lo)} m, höchster ${Math.round(hi)} m`,
  };
}
export { escape };
