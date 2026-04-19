import asyncio
import json
import websockets
import aiohttp

API_KEY = "17ce5684-a28a-40ca-9944-5b89bb2e1840"

BUY_INSTRUCTIONS = ["Buy", "BuyExactSolIn"]
SWAP_INSTRUCTIONS = ["PreSolSwap", "SwapWithDestination", "Swap2", "Swap", "SwapTob", "SwapToc", "RouteSwap", "SwapWithSolFeeLog",]


WS_URL = f"wss://mainnet.helius-rpc.com/?api-key={API_KEY}"
ENCH_RPC_URL = f"https://api.helius.xyz/v0/transactions/?api-key={API_KEY}"
METEORA_PROGRAM = "dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN"
PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"

MIN_SOL = 1
WSOL_MINT = "So11111111111111111111111111111111111111112"

queue = asyncio.Queue()
seen = set()


# =========================
# PARSE TX (без изменений)
# =========================
def parse_tx(tx):
    try:
        if not tx:
            return None

        transfers = tx.get("nativeTransfers") or []
        if not transfers:
            return None

        sol_amount = 0
        for t in transfers:
            if t.get("mint") is None:
                sol_amount = max(sol_amount, abs(t.get("amount", 0)))

        sol_amount /= 1e9

        if sol_amount < MIN_SOL:
            return None

        token_transfers = tx.get("tokenTransfers") or []
        mint = None

        for t in token_transfers:
            m = t.get("mint")
            if m and m != WSOL_MINT:
                mint = m
                break

        if not mint:
            return None

        return {
            "sol": sol_amount,
            "mint": mint,
            "buyer": tx.get("feePayer")
        }

    except:
        return None


# =========================
# RPC CALL (без изменений)
# =========================
async def get_tx(session, signature):
    try:
        async with session.post(ENCH_RPC_URL, json={
            "transactions": [signature]
        }) as response:

            data = await response.json()

            if isinstance(data, list) and len(data) > 0:
                return data[0]

            return None

    except:
        return None


# =========================
# WORKER (НОВОЕ)
# =========================
async def worker(session, worker_id):
    while True:
        signature = await queue.get()

        try:
            tx = await get_tx(session, signature)
            trade = parse_tx(tx)

            if trade and trade["buyer"] != "Gygj9QQby4j2jryqyqBHvLP7ctv2SaANgh4sCb69BUpA":
                print(f"[W{worker_id}] 🔥", trade)

        except Exception as e:
            print(f"[W{worker_id}] error:", e)

        queue.task_done()


# =========================
# WS PRODUCER (почти без изменений)
# =========================
async def ws_listener():
    async with websockets.connect(WS_URL) as ws:
        print("WS CONNECTED")

        await ws.send(json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "logsSubscribe",
            "params": [
                {"mentions": [PUMP_PROGRAM]},
                {"commitment": "confirmed"}
            ]
        }))

        while True:
            msg = json.loads(await ws.recv())

            if msg.get("method") != "logsNotification":
                continue

            value = msg["params"]["result"]["value"]
            signature = value["signature"]
            logs = value["logs"]

            if signature in seen:
                continue
            seen.add(signature)

            instruction = next(
                (log.split("Instruction: ")[1]
                 for log in logs
                 if "Instruction:" in log),
                None
            )
            if instruction in BUY_INSTRUCTIONS or instruction in SWAP_INSTRUCTIONS:
                print(signature, instruction)
                await queue.put(signature)


# =========================
# MAIN
# =========================
async def main():
    async with aiohttp.ClientSession() as session:

        # 🔥 запускаем 5 воркеров
        workers = [
            asyncio.create_task(worker(session, i))
            for i in range(5)
        ]

        await asyncio.gather(
            ws_listener(),
            *worker()
        )


asyncio.run(main())