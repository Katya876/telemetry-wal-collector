'use strict';

const fs = require('fs');
const path = require('path');
const { validateScalar } = require('./validate');

/** Окно видимости на 3600 точек: одна точка = одно значение. */
class TelemetryWindow {
  constructor(trendId, capacity = 3600) {
    if (capacity < 1) throw new RangeError('capacity must be positive');
    this.trendId = trendId;
    this.capacity = capacity;
    this.points = [];
  }

  add(ts, value) {
    this.points.push({ t: ts, v: value });
    if (this.points.length > this.capacity) {
      this.points.splice(0, this.points.length - this.capacity);
    }
  }

  toArray() {
    return this.points.slice();
  }
}

class WindowManager {
  constructor(trendIds, capacity = 3600) {
    this.capacity = capacity;
    this.windows = new Map();
    for (const id of trendIds) this.windows.set(id, new TelemetryWindow(id, capacity));
  }

  add(trendId, ts, value) {
    const window = this.windows.get(trendId);
    if (!window) throw new Error(`unknown trend: ${trendId}`);
    window.add(ts, value);
  }

  sizes() {
    return Object.fromEntries([...this.windows].map(([id, w]) => [id, w.points.length]));
  }

  toJSON() {
    return {
      capacity: this.capacity,
      trends: Object.fromEntries([...this.windows].map(([id, w]) => [id, w.toArray()])),
      validator: validateScalar(1.25, 'float'),
    };
  }

  save(target) {
    const file = path.resolve(target);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, JSON.stringify(this.toJSON(), null, 0), 'utf8');
    return file;
  }
}

function main() {
  const root = path.resolve(__dirname, '..');
  const input = process.argv[2] || path.join(root, 'data', 'window_snapshot.json');
  const output = process.argv[3] || path.join(root, 'data', 'window_js.json');

  if (!fs.existsSync(input)) {
    console.error(`Нет снимка ${input}. Сначала запустите: python main.py --ticks 2`);
    process.exitCode = 1;
    return;
  }

  const snapshot = JSON.parse(fs.readFileSync(input, 'utf8'));
  const manager = new WindowManager(Object.keys(snapshot.trends), snapshot.capacity || 3600);
  let total = 0;
  for (const [trendId, points] of Object.entries(snapshot.trends)) {
    for (const point of points) {
      manager.add(trendId, point.t, point.v);
      total += 1;
    }
  }
  const saved = manager.save(output);
  console.log(`JS: трендов=${manager.windows.size}, точек=${total}, ёмкость=${manager.capacity}`);
  console.log(`JS: снимок сохранён -> ${saved}`);
  console.log('JS: валидатор', validateScalar(12.5, 'float'));
}

module.exports = { TelemetryWindow, WindowManager, main };

if (require.main === module) main();
