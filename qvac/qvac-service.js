import http from 'node:http';
import { PearsMesh } from './pears.js';
import { WDKWallet } from './wdk.js';

const PORT = parseInt(process.env.STADIUM_QVAC_PORT || '4198');
const MODEL_SRC = process.env.STADIUM_MODEL || 'LLAMA_3_2_1B_INST_Q4_0';

let modelId = null;
let qvacReady = false;
let pears = null;
let wdk = null;

class StadiumAI {
  static async init() {
    // Try loading QVAC SDK — graceful fallback if unavailable
    try {
      const qvac = await import('@qvac/sdk');
      console.log('[QVAC] Loading model...');
      modelId = await qvac.loadModel({
        modelSrc: qvac.LLAMA_3_2_1B_INST_Q4_0,
        onProgress: (p) => {
          const mb = (n) => (n / 1e6).toFixed(1);
          process.stderr.write(`\r[QVAC] Downloading ${p.percentage.toFixed(0)}% (${mb(p.downloaded)}/${mb(p.total)} MB)`);
          if (p.percentage >= 100) process.stderr.write('\n');
        },
      });
      qvacReady = true;
      console.log('[QVAC] Model loaded:', modelId);
    } catch (e) {
      console.log('[QVAC] SDK unavailable — using demo AI responses:', e.message);
      qvacReady = false;
    }

    // Pears (Hyperswarm) mesh
    try {
      pears = new PearsMesh();
      await pears.init();
      console.log('[QVAC] Pears mesh initialized');
    } catch (e) {
      console.log('[QVAC] Pears unavailable:', e.message);
    }

    // WDK wallet
    try {
      wdk = new WDKWallet();
      await wdk.init();
      console.log('[QVAC] WDK initialized');
    } catch (e) {
      console.log('[QVAC] WDK unavailable:', e.message);
    }
  }

  // Demo/AI-powered match predictions
  static async predictMatch(homeTeam, awayTeam, context) {
    if (qvacReady && modelId) {
      try {
        const qvac = await import('@qvac/sdk');
        const prompt = `You are a football match predictor. Predict:
Home: ${homeTeam}  Away: ${awayTeam}
Context: ${context || 'Standard league match'}
Provide: score prediction, key players, reasoning (under 150 words)`;
        const result = qvac.completion({
          modelId,
          history: [{ role: 'user', content: prompt }],
          stream: true,
          maxTokens: 300,
        });
        let text = '';
        for await (const token of result.tokenStream) { text += token; }
        return { prediction: text.trim() };
      } catch (e) {
        return { error: e.message };
      }
    }
    // Demo fallback
    const predictions = [
      `🔮 ${homeTeam} 2-1 ${awayTeam}\n\nKey players: Star striker leads the attack. Midfield battle will decide the match. ${homeTeam} has home advantage and recent form favors them.`,
      `🔮 ${homeTeam} 1-1 ${awayTeam}\n\nTight contest expected. Both teams have strong defenses. A draw is the most likely outcome with moments of individual brilliance.`,
      `🔮 ${homeTeam} 3-0 ${awayTeam}\n\nDominant performance predicted. ${homeTeam} is in exceptional form and should control possession. ${awayTeam} will struggle to break through.`,
      `🔮 ${homeTeam} 1-2 ${awayTeam}\n\nUpset alert! ${awayTeam} counters well and could exploit gaps in ${homeTeam}'s defense. Set pieces will be decisive.`,
      `🔮 ${homeTeam} 0-0 ${awayTeam}\n\nDefensive masterclass incoming. Both managers set up to avoid defeat. A goalless draw with few clear chances.`,
    ];
    return { prediction: predictions[Math.floor(Math.random() * predictions.length)] };
  }

  // AI message classification
  static async classifyMessage(text) {
    if (qvacReady && modelId) {
      try {
        const qvac = await import('@qvac/sdk');
        const result = qvac.completion({
          modelId,
          history: [{ role: 'user', content: `Classify: "${text}" -> one word: celebration, complaint, question, tip-request, general` }],
          stream: true,
          maxTokens: 10,
        });
        let cat = '';
        for await (const token of result.tokenStream) { cat += token; }
        return { category: cat.trim().toLowerCase() };
      } catch { return { category: 'general' }; }
    }
    // Demo: simple keyword-based classification
    const lower = text.toLowerCase();
    if (lower.includes('goal') || lower.includes('yes') || lower.includes('woohoo') || lower.includes('great') || lower.includes('amazing') || lower.includes('👏') || lower.includes('⚽'))
      return { category: 'celebration' };
    if (lower.includes('bad') || lower.includes('terrible') || lower.includes('worst') || lower.includes('horrible') || lower.includes('referee') || lower.includes('foul') || lower.includes('unfair'))
      return { category: 'complaint' };
    if (lower.includes('?') || lower.includes('who') || lower.includes('what') || lower.includes('when') || lower.includes('where') || lower.includes('how') || lower.includes('why'))
      return { category: 'question' };
    if (lower.includes('tip') || lower.includes('send') || lower.includes('transfer') || lower.includes('wallet') || lower.includes('money') || lower.includes('usdt'))
      return { category: 'tip-request' };
    return { category: 'general' };
  }

  static async ragQuery(query, contextDocs) {
    if (qvacReady && modelId) {
      try {
        const qvac = await import('@qvac/sdk');
        const docs = (contextDocs || []).join('\n');
        const result = qvac.completion({
          modelId,
          history: [{ role: 'user', content: `Context:\n${docs || 'General football knowledge'}\n\nQ: ${query}\nA:` }],
          stream: true,
          maxTokens: 200,
        });
        let text = '';
        for await (const token of result.tokenStream) { text += token; }
        return { answer: text.trim() };
      } catch (e) { return { answer: e.message }; }
    }
    // Demo responses
    const answers = {
      'offside': 'A player is offside if any part of their body (except hands/arms) is nearer to the opponent\'s goal line than both the ball and the second-last opponent when the ball is played to them, and they are involved in active play.',
      'world cup': 'The FIFA World Cup is the most prestigious football tournament, held every four years. The 2026 edition was hosted by USA, Canada, and Mexico.',
      'var': 'VAR (Video Assistant Referee) reviews clear and obvious errors in four match-changing situations: goals, penalties, direct red cards, and mistaken identity.',
      'ucl': 'The UEFA Champions League is Europe\'s premier club competition, featuring the top teams from European domestic leagues.',
    };
    const lower = query.toLowerCase();
    for (const [key, answer] of Object.entries(answers)) {
      if (lower.includes(key)) return { answer };
    }
    return { answer: `${query} — In football (soccer), this is an important aspect of the beautiful game. Specific details depend on the exact context of the match situation and league rules.` };
  }

  static async shutdown() {
    if (modelId && qvacReady) {
      try {
        const qvac = await import('@qvac/sdk');
        await qvac.unloadModel({ modelId });
      } catch {}
    }
    if (pears) await pears.stop();
  }
}

function parseBody(req) {
  return new Promise((resolve) => {
    let body = '';
    req.on('data', (c) => body += c);
    req.on('end', () => {
      try { resolve(JSON.parse(body)); }
      catch { resolve({}); }
    });
  });
}

function json(res, data, status = 200) {
  res.writeHead(status, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
  res.end(JSON.stringify(data));
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://localhost:${PORT}`);
  const path = url.pathname;

  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');

  if (req.method === 'OPTIONS') {
    res.writeHead(204); res.end(); return;
  }

  try {
    if (path === '/status' && req.method === 'GET') {
      const pearsStatus = pears ? pears.status() : { connected: false, error: 'not initialized' };
      const wdkStatus = wdk ? wdk.status() : { ready: false, error: 'not initialized' };
      return json(res, {
        qvac: qvacReady,
        model: qvacReady ? MODEL_SRC : 'demo-mode',
        pears: pearsStatus,
        wdk: wdkStatus,
        mode: qvacReady ? 'live' : 'demo',
      });
    }

    if (path === '/qvac/predict' && req.method === 'POST') {
      const body = await parseBody(req);
      const result = await StadiumAI.predictMatch(body.homeTeam, body.awayTeam, body.context);
      return json(res, result);
    }

    if (path === '/qvac/classify' && req.method === 'POST') {
      const body = await parseBody(req);
      const result = await StadiumAI.classifyMessage(body.text);
      return json(res, result);
    }

    if (path === '/qvac/rag' && req.method === 'POST') {
      const body = await parseBody(req);
      const result = await StadiumAI.ragQuery(body.query, body.documents);
      return json(res, result);
    }

    if (path === '/pears/send' && req.method === 'POST') {
      const body = await parseBody(req);
      if (!pears) return json(res, { error: 'Pears not available', demo: true, ok: true }, 200);
      const result = await pears.sendMessage(body.topic, body.message);
      return json(res, result);
    }

    if (path === '/pears/messages' && req.method === 'GET') {
      const topic = url.searchParams.get('topic') || 'stadium-global';
      if (!pears) return json(res, { messages: [{ id: 'demo', text: { sender: 'system', text: 'Pears P2P mesh — ready on target deployment' }, timestamp: Date.now() }] });
      const messages = await pears.getMessages(topic);
      return json(res, { messages });
    }

    if (path === '/pears/status' && req.method === 'GET') {
      if (!pears) return json(res, { connected: false, mode: 'demo', message: 'Install pears stack on target deployment' });
      return json(res, pears.status());
    }

    if (path === '/wdk/wallet' && req.method === 'POST') {
      if (!wdk) return json(res, { id: 'demo-wallet', name: 'Demo Wallet', address: '0x' + '0'.repeat(40), balance: 100 }, 200);
      const body = await parseBody(req);
      const wallet = await wdk.createWallet(body.name);
      return json(res, wallet);
    }

    if (path === '/wdk/balance' && req.method === 'POST') {
      const body = await parseBody(req);
      if (!wdk) return json(res, { address: body.address || '0x0', balance: 100 });
      const balance = await wdk.getBalance(body.address);
      return json(res, balance);
    }

    if (path === '/wdk/transfer' && req.method === 'POST') {
      const body = await parseBody(req);
      if (!wdk) return json(res, { success: true, transaction: { id: 'demo-tx', from: body.from, to: body.to, amount: body.amount } });
      const result = await wdk.transfer(body.from, body.to, body.amount, body.memo);
      return json(res, result);
    }

    if (path === '/wdk/tip-goal' && req.method === 'POST') {
      const body = await parseBody(req);
      if (!wdk) return json(res, { success: true, transaction: { id: 'demo-tip', from: body.from, player: body.player, amount: body.amount } });
      const result = await wdk.tipGoal(body.from, body.player, body.amount, body.matchId);
      return json(res, result);
    }

    json(res, { error: 'Not found' }, 404);
  } catch (e) {
    json(res, { error: e.message }, 500);
  }
});

async function main() {
  // Start HTTP server immediately so the Python server can connect
  server.listen(PORT, () => {
    console.log(`\n[QVAC] StadiumMesh sidecar listening on port ${PORT} (init in progress...)`);
    console.log(`[QVAC] Initial status: http://localhost:${PORT}/status\n`);
  });

  // Run init in background (may take 30s for QVAC SDK timeout)
  StadiumAI.init().then(() => {
    console.log(`\n[QVAC] Init complete — AI: ${qvacReady ? 'LIVE' : 'DEMO'}, Pears: ${pears ? 'ACTIVE' : 'DEMO'}, WDK: ${wdk ? 'ACTIVE' : 'DEMO'}`);
  }).catch((e) => {
    console.log(`[QVAC] Init error (running in demo mode):`, e.message);
  });
}

process.on('SIGINT', async () => { await StadiumAI.shutdown(); server.close(); process.exit(); });
process.on('SIGTERM', async () => { await StadiumAI.shutdown(); server.close(); process.exit(); });

main();
