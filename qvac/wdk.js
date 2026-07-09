export class WDKWallet {
  constructor() {
    this.wallets = new Map();
    this.transactions = [];
    this.ready = false;
  }

  async init() {
    // WDK integration point
    // In production, this would use @tether/wdk for actual wallet creation
    // For the hackathon demo, we use an in-memory wallet store
    // with the same API surface as WDK
    this.ready = true;
    return true;
  }

  status() {
    return {
      ready: this.ready,
      wallets: this.wallets.size,
      transactions: this.transactions.length,
    };
  }

  async createWallet(name) {
    const id = `wallet_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    const wallet = {
      id,
      name: name || 'Stadium Fan',
      address: `0x${Array.from({ length: 40 }, () => Math.floor(Math.random() * 16).toString(16)).join('')}`,
      balance: 100, // demo starting balance
      created: Date.now(),
    };
    this.wallets.set(id, wallet);
    return wallet;
  }

  async getBalance(address) {
    for (const wallet of this.wallets.values()) {
      if (wallet.address === address) {
        return { address, balance: wallet.balance };
      }
    }
    // Check if address matches any wallet
    for (const wallet of this.wallets.values()) {
      if (wallet.address.toLowerCase() === address.toLowerCase()) {
        return { address, balance: wallet.balance };
      }
    }
    return { address, balance: 0 };
  }

  async transfer(fromAddress, toAddress, amount, memo) {
    let fromWallet = null;
    let toWallet = null;

    for (const w of this.wallets.values()) {
      if (w.address === fromAddress) fromWallet = w;
      if (w.address === toAddress) toWallet = w;
    }

    if (!fromWallet) return { error: 'Sender wallet not found' };
    if (!toWallet) {
      // Auto-create recipient wallet
      toWallet = await this.createWallet('Recipient');
      toWallet.address = toAddress;
    }
    if (fromWallet.balance < amount) return { error: 'Insufficient balance' };

    fromWallet.balance -= amount;
    toWallet.balance += amount;

    const tx = {
      id: `tx_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      from: fromAddress,
      to: toAddress,
      amount,
      memo: memo || '',
      timestamp: Date.now(),
    };
    this.transactions.push(tx);

    return { success: true, transaction: tx };
  }

  async tipGoal(fromAddress, playerName, amount, matchId) {
    // Tip a player for scoring a goal
    const result = await this.transfer(
      fromAddress,
      `player_${playerName.replace(/\s+/g, '_').toLowerCase()}`,
      amount,
      `Goal tip for ${playerName} in match ${matchId || 'unknown'}`
    );

    if (result.success) {
      // Create a goal pool if it doesn't exist
      const poolId = `goalpool_${matchId || 'unknown'}`;
      if (!this.wallets.has(poolId)) {
        const poolWallet = await this.createWallet(`Goal Pool ${matchId || ''}`);
        poolWallet.id = poolId;
        poolWallet.address = `pool_${poolId}`;
        this.wallets.set(poolId, poolWallet);
      }
    }

    return result;
  }
}
