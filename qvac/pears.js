import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { mkdirSync, existsSync } from 'node:fs';

let Hyperswarm, Hypercore, Hyperbee, b4a;
try {
  Hyperswarm = (await import('hyperswarm')).default;
  Hypercore = (await import('hypercore')).default;
  Hyperbee = (await import('hyperbee')).default;
  b4a = await import('b4a');
} catch (e) {
  console.log('[Pears] P2P stack not available:', e.message);
}

export class PearsMesh {
  constructor() {
    this.swarm = null;
    this.cores = new Map();
    this.bees = new Map();
    this.connections = new Set();
    this.storageDir = process.env.STADIUM_PEARS_DIR || join(tmpdir(), 'stadiummesh-pears');
    if (!existsSync(this.storageDir)) {
      mkdirSync(this.storageDir, { recursive: true });
    }
  }

  async init() {
    if (!Hyperswarm) return false;
    try {
      this.swarm = new Hyperswarm();
      this.swarm.on('connection', (conn, info) => {
        this.connections.add(conn);
        conn.on('close', () => this.connections.delete(conn));
      });
      const topicBuffer = b4a.from(process.env.STADIUM_TOPIC || 'stadium-mesh-global', 'hex');
      const discovery = this.swarm.join(topicBuffer, { server: true, client: true });
      await discovery.flushed();
      const corePath = join(this.storageDir, 'stadium-global');
      const core = new Hypercore(corePath);
      await core.ready();
      this.cores.set('stadium-global', core);
      const bee = new Hyperbee(core, { keyEncoding: 'utf-8', valueEncoding: 'json' });
      await bee.ready();
      this.bees.set('stadium-global', bee);
      return true;
    } catch (e) {
      console.log('[Pears] Init error:', e.message);
      return false;
    }
  }

  status() {
    return {
      connected: this.swarm ? true : false,
      peers: this.swarm ? this.swarm.connections : 0,
      topics: Array.from(this.cores.keys()),
      connections: this.connections.size,
    };
  }

  async sendMessage(topic = 'stadium-global', message) {
    if (!this.bees.has(topic)) {
      const corePath = join(this.storageDir, topic);
      const core = new Hypercore(corePath);
      await core.ready();
      this.cores.set(topic, core);
      const bee = new Hyperbee(core, { keyEncoding: 'utf-8', valueEncoding: 'json' });
      await bee.ready();
      this.bees.set(topic, bee);
    }
    const bee = this.bees.get(topic);
    const entry = { id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, timestamp: Date.now(), ...message };
    await bee.put(entry.id, entry);
    return { success: true, id: entry.id };
  }

  async getMessages(topic = 'stadium-global', limit = 50) {
    if (!this.bees.has(topic)) return [];
    const bee = this.bees.get(topic);
    const messages = [];
    for await (const { value } of bee.createReadStream({ limit, reverse: true })) {
      messages.push(value);
    }
    return messages;
  }

  async stop() {
    for (const bee of this.bees.values()) { try { await bee.close(); } catch {} }
    for (const core of this.cores.values()) { try { await core.close(); } catch {} }
    if (this.swarm) { this.swarm.destroy(); }
  }
}
