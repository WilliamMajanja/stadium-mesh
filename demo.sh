#!/usr/bin/env bash
# StadiumMesh Demo Script — Tether Developers Cup 2026
# Screen record this for your BUIDL demo video
set -euo pipefail

HOST="http://localhost:4280"
clear

echo "═══════════════════════════════════════════════════════════════════"
echo "  🏟️  STADIUMMESH — DEMO VIDEO WALKTHROUGH"
echo "  ⚽  Football Fan Mesh • Local AI (QVAC) • P2P (Pears) • Tips (WDK)"
echo "═══════════════════════════════════════════════════════════════════"
echo ""
echo "   📺  Open the dashboard in your browser: $HOST/dashboard"
echo "   🎥  Start screen recording now!"
echo ""
read -p "   Press Enter to begin demo..."

# ── STEP 1: STATUS ──────────────────────────────────────────────────
step() { echo; echo "──────────────────────────────────────────────────────"; echo "  ▶ $1"; echo "──────────────────────────────────────────────────────"; }

step "1/10 — Server Status"
echo ""
curl -s $HOST/status | python3 -c "
import sys,json
d = json.load(sys.stdin)
print(f'   🏟  Stadium:     {d[\"stadium\"]}')
print(f'   ⚽  Match:       {d[\"match\"][\"home_team\"]} vs {d[\"match\"][\"away_team\"]}')
print(f'   🤖  QVAC AI:     {\"✅\" if d[\"qvac\"] else \"🔄\"}')
print(f'   📡  Pears P2P:   {\"✅\" if d[\"pears\"] else \"🔄\"}')
print(f'   💰  WDK Wallet:  {\"✅\" if d[\"wdk\"] else \"🔄\"}')
print(f'   📊  Dashboard:   $HOST/dashboard')
"
sleep 2

step "2/10 — Start a Match"
echo ""
curl -s -X POST $HOST/match/start \
  -d '{"home":"Arsenal","away":"Chelsea"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json
d = json.load(sys.stdin)
print(f'   ⚽  KICK OFF! {d[\"match\"][\"home_team\"]} vs {d[\"match\"][\"away_team\"]}')
"
echo "   👉  Check the dashboard — the scoreboard should show LIVE"
sleep 2

step "3/10 — Score a Goal (with celebration)"
echo ""
curl -s -X POST $HOST/match/goal \
  -d '{"team":"home","scorer":"Bukayo Saka","minute":23}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json
d = json.load(sys.stdin)
g = d['goal']
print("   ⚽  GOOOOOAAAALLLL! %s at %s" % (g["scorer"], g["minute"]))
print("   📋  Score: %s scores!" % g["team"])
"
echo "   👉  Check dashboard — goal alert should flash!"
sleep 2

step "4/10 — Second Goal"
echo ""
curl -s -X POST $HOST/match/goal \
  -d '{"team":"away","scorer":"Cole Palmer","minute":45}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin); g=d['goal']
print(f'   ⚽  GOAL! {g[\"scorer\"]} equalizes at {g[\"minute\"]}'\')
"
sleep 2

step "5/10 — AI Match Prediction (QVAC)"
echo ""
echo "   🧠  Asking QVAC AI to predict the match outcome..."
echo "   🤖  QVAC SDK runs Llama 3.2 1B entirely on-device — no cloud!"
echo ""
curl -s -X POST $HOST/qvac/predict \
  -d '{"homeTeam":"Arsenal","awayTeam":"Chelsea","context":"London derby, 1-1 at half-time"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   🔮  PREDICTION:')
print(f'   {d.get(\"prediction\",\"\")}')
"
sleep 3

step "6/10 — Fan Message with AI Classification (QVAC)"
echo ""
echo "   💬  Sending fan messages — QVAC auto-classifies them!"
echo ""
curl -s -X POST $HOST/fan/message \
  -d '{"text":"What a goal from Saka! Incredible!! 🔥","sender":"Gooner42"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   📝  \"{d[\"message\"][\"text\"]}\"')
print(f'   🏷  AI classified as: {d[\"category\"].upper()}')
"
sleep 1
curl -s -X POST $HOST/fan/message \
  -d '{"text":"The referee is terrible today","sender":"Blue19"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   📝  \"{d[\"message\"][\"text\"]}\"')
print(f'   🏷  AI classified as: {d[\"category\"].upper()}')
"
sleep 1
curl -s -X POST $HOST/fan/message \
  -d '{"text":"Who scored for Chelsea?","sender":"Fan22"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   📝  \"{d[\"message\"][\"text\"]}\"')
print(f'   🏷  AI classified as: {d[\"category\"].upper()}')
"
echo "   👉  Check dashboard chat — messages show with category badges!"
sleep 2

step "7/10 — RAG Knowledge Base (QVAC)"
echo ""
echo "   📚  QVAC RAG — ask questions about football!"
echo ""
curl -s -X POST $HOST/qvac/rag \
  -d '{"query":"What is the offside rule?"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   ❓  What is the offside rule?')
print(f'   💡  {d.get(\"answer\",\"\")[:200]}')
"
sleep 2

step "8/10 — Create Wallet & Send Tips (WDK)"
echo ""
echo "   💰  WDK Self-Custodial Wallet — fans hold their own keys!"
echo ""
echo "   👛  Creating fan wallet..."
curl -s -X POST $HOST/wdk/wallet \
  -d '{"name":"Gooner42 Fan Wallet"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   ✅  Wallet created!')
print(f'   📬  Address: {d[\"address\"][:20]}...')
print(f'   💰  Balance: {d[\"balance\"]} USDt')
"
sleep 1
echo ""
echo "   💸  Sending tip for that goal!"
curl -s -X POST $HOST/wdk/tip-goal \
  -d '{"from":"0xfanwallet123","player":"Bukayo Saka","amount":5,"matchId":"ars-chel-2026"}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   ✅  Tip sent! {d.get(\"success\",False)}')
print(f'   ⚽  Fan tipped Bukayo Saka 5 USDt for his goal!')
"
sleep 2

step "9/10 — P2P Fan Messaging (Pears)"
echo ""
echo "   📡  PEARS P2P MESH — distributed fan messaging!"
echo "   🔗  Built on Hyperswarm + Hypercore + Hyperbee"
echo ""
curl -s -X POST $HOST/pears/send \
  -d '{"topic":"stadium-global","message":{"text":"What a match! Arsenal playing beautifully!","sender":"Gooner42"}}' \
  -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   📡  P2P message broadcast: {d.get(\"success\",False)}')
print(f'   🌐  Message distributed across Pears P2P network!')
"
sleep 1

step "10/10 — Final Status & Full Time"
echo ""
curl -s $HOST/status | python3 -c "
import sys,json
d = json.load(sys.stdin)
m = d['match']
print(f'   ⚽  FINAL SCORE: {m[\"home_team\"]} {m[\"home_score\"]} - {m[\"away_score\"]} {m[\"away_team\"]}')
print(f'   👥  Messages: {d[\"messages\"]}  |  🎯  Predictions: {d[\"predictions\"]}  |  💰  Tips: {d[\"tips\"]}')
"
echo ""
curl -s -X POST $HOST/match/stop -H 'Content-Type: application/json' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print(f'   🔴  FULL TIME! Match ended.')
"
sleep 1

echo ""
echo "═══════════════════════════════════════════════════════════════════"
echo "  ✅  DEMO COMPLETE!"
echo ""
echo "  🏟️  StadiumMesh integrates THREE Tether SDKs:"
echo "  🧠  QVAC — On-device AI (predictions, classification, RAG)"
echo "  📡  Pears — P2P mesh (Hyperswarm fan messaging)"
echo "  💰  WDK — Self-custodial wallets (tips & goal celebrations)"
echo ""
echo "  📺  Dashboard: $HOST/dashboard"
echo "  💻  GitHub:    https://github.com/WilliamMajanja/stadium-mesh"
echo "═══════════════════════════════════════════════════════════════════"