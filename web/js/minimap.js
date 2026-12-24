// Runde Übersichtskarte. Das Straßennetz wird einmal vorgezeichnet und dann nur noch gedreht.

const SIZE = 3000;

export class Minimap {
  constructor(canvas, city) {
    this.canvas = canvas; this.ctx = canvas.getContext('2d'); this.city = city;
    const b = city.bounds, span = Math.max(b.x1 - b.x0, b.y1 - b.y0) + 400;
    this.scale = SIZE / span;
    this.x0 = b.x0 - 200; this.y1 = b.y1 + 200;
    this.base = this.layer((b.x1 - b.x0 + 400) * this.scale, (b.y1 - b.y0 + 400) * this.scale);
    this.known = this.layer(this.base.canvas.width, this.base.canvas.height);
    this.base.lineCap = this.known.lineCap = 'round';
    for (const rank of [0, 1, 2, 3, 4]) {
      this.base.strokeStyle = ['#5c6470', '#8d95a1', '#c3c7ce', '#eceae4', '#ffffff'][rank];
      this.base.lineWidth = (7 + rank * 3.5) * Math.max(this.scale, 0.18);
      for (const edge of city.streets) if (edge.rank === rank) this.trace(this.base, edge.coords);
    }
    this.known.strokeStyle = '#f9bd12';
    this.known.lineWidth = 12 * Math.max(this.scale, 0.18);
    this.route = null;
  }

  layer(width, height) {
    const canvas = document.createElement('canvas');
    canvas.width = Math.ceil(width); canvas.height = Math.ceil(height);
    return canvas.getContext('2d');
  }

  trace(ctx, coords) {
    ctx.beginPath();
    for (let i = 0; i < coords.length; i += 2) ctx.lineTo((coords[i] - this.x0) * this.scale, (this.y1 - coords[i + 1]) * this.scale);
    ctx.stroke();
  }

  discover(edge) { this.trace(this.known, edge.coords); }

  draw([x, y], yaw, goal, meters = 420) {
    const { ctx, canvas } = this, half = canvas.width / 2, zoom = half / (meters * this.scale);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = '#20242c';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.translate(half, half * 1.2);
    ctx.rotate(-yaw);
    ctx.scale(zoom, zoom);
    ctx.translate(-(x - this.x0) * this.scale, -(this.y1 - y) * this.scale);
    ctx.drawImage(this.base.canvas, 0, 0);
    ctx.drawImage(this.known.canvas, 0, 0);
    if (this.route) {
      ctx.strokeStyle = '#35b6ff'; ctx.lineWidth = 15 * this.scale; ctx.lineJoin = 'round';
      this.trace(ctx, this.route);
    }
    if (goal) {
      ctx.fillStyle = '#ff4b3e'; ctx.beginPath();
      ctx.arc((goal[0] - this.x0) * this.scale, (this.y1 - goal[1]) * this.scale, 20 * this.scale, 0, 7); ctx.fill();
    }
    ctx.setTransform(1, 0, 0, 1, half, half * 1.2);
    ctx.fillStyle = '#e0261a'; ctx.strokeStyle = '#fff'; ctx.lineWidth = 5; ctx.lineJoin = 'round';
    ctx.beginPath(); ctx.moveTo(0, -20); ctx.lineTo(15, 16); ctx.lineTo(0, 8); ctx.lineTo(-15, 16); ctx.closePath();
    ctx.stroke(); ctx.fill();
  }
}
