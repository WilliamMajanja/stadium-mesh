import Hyperswarm from 'hyperswarm';
import Hypercore from 'hypercore';
import Hyperbee from 'hyperbee';
import b4a from 'b4a';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { mkdirSync, existsSync } from 'node:fs';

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
    this.swarm = new Hyperswarm();

    this.swarm.on('connection', (conn, info) => {
      this.connections.add(conn);
      conn.on('close', () => this.connections.delete(conn));
    });

    // Join the global stadium topic
    const topicBuffer = b4a.from(process.env.STADIUM_TOPIC || 'stadium-mesh-global', 'hex');
    const discovery = this.swarm.join(topicBuffer, { server: true, client: true });
    await discovery.flushed();

    // Create a Hypercore + Hyperbee for persistent messages
    const corePath = join(this.storageDir, 'stadium-global');
    const core = new Hypercore(corePath);
    await core.ready();
    this.cores.set('stadium-global', core);

    const bee = new Hyperbee(core, {
      keyEncoding: 'utf-8',
      valueEncoding: 'json',
    });
    await bee.ready();
    this.bees.set('stadium-global', bee);

    return true;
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
      // Auto-create topic core
      const corePath = join(this.storageDir, topic);
      const core = new Hypercore(corePath);
      await core.ready();
      this.cores.set(topic, core);

      const bee = new Hyperbee(core, {
        keyEncoding: 'utf-8',
        valueEncoding: 'json',
      });
      await bee.ready();
      this.bees.set(topic, bee);
    }

    const bee = this.bees.get(topic);
    const entry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      timestamp: Date.now(),
      ...message,
    };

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
    for (const bee of this.bees.values()) {
      try { await bee.close(); } catch {}
    }
    for (const core of this.cores.values()) {
      try { await core.close(); } catch {}
    }
    if (this.swarm) {
      this.swarm.destroy();
    }
  }
}
