import asyncio
import aiohttp
from typing import Dict, Any, Optional



RPC_URL = "https://mainnet.helius-rpc.com/?api-key=17ce5684-a28a-40ca-9944-5b89bb2e1840"


def parse_tx_buy(tx: dict):
    if not tx:
        return None
    
    
    meta = tx["result"]["meta"]
    msg = tx["result"]["transaction"]["message"]
    buyer = next(k["pubkey"] for k in tx["result"]["transaction"]["message"]["accountKeys"] if k.get("signer"))

    lamports_spent = 0

    for ix in msg["instructions"]:
        if ix.get("programId") == "11111111111111111111111111111111":
            info = ix.get("parsed", {}).get("info", {})
            if info.get("source") == buyer:
                lamports_spent += info.get("lamports", 0)

    for inner in meta.get("innerInstructions", []):
        for ix in inner.get("instructions", []):
            if ix.get("programId") == "11111111111111111111111111111111":
                info = ix.get("parsed", {}).get("info", {})
                if info.get("source") == buyer:
                    lamports_spent += info.get("lamports", 0)
    
    fee = meta.get("fee", 0)

    total_sol = (fee + lamports_spent) / 1e9
    mint = mint = next(ix["parsed"]["info"]["mint"] for inner in tx["result"]["meta"]["innerInstructions"] for ix in inner["instructions"] if ix.get("program") == "spl-token" and "mint" in ix.get("parsed", {}).get("info", {}))
    liq_pool = lp = next(ix["parsed"]["info"]["authority"] for inner in tx["result"]["meta"]["innerInstructions"] for ix in inner["instructions"] if ix.get("program") == "spl-token" and "authority" in ix.get("parsed", {}).get("info", {}))
    
    data = {
        "buyer" : buyer,
        "sol_buy" : total_sol,
        "mint" : mint,
        "liq_pool" : liq_pool,
    }
    
    return data






async def get_tx(session, signature):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTransaction",
        "params": [
            signature,
            {
                "commitment": "finalized",
                "encoding": "jsonParsed",
                "maxSupportedTransactionVersion": 0
            }
        ]
    }

    async with session.post(RPC_URL, json=payload) as response:
        data = await response.json()
        
        return data

async def main():
    signature = "2f8sjqWb8Dfc1jVNVbXAVJRKMrVRrRD8QtSctoHdHjTnVp1mMSSARTKPjpEP1ZQ9uMnKRo9XMx8n4xYmoXwdkKB9"

    async with aiohttp.ClientSession() as session:
        tx = await get_tx(session, signature)
        trade = extract_swap(tx)


        print(tx)




asyncio.run(main())