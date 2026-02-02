import asyncio
import aiohttp
import json
import os
import pandas as pd
from datetime import datetime

# --- MISSION PARAMETERS ---
SEARCH_QUERY = "iran"
VAL_THRESHOLD = 2000.0       # MIN $2k
COUNT_THRESHOLD = 5          # MIN 5 Bets
MAX_EVENTS = 20              # Event search depth
FOLDER_NAME = "Polymarket_Deep_Analysis"

class PolymarketDeepArchitect:
    def __init__(self, query):
        self.query = query.lower()
        self.base_gamma = "https://gamma-api.polymarket.com"
        self.base_data = "https://data-api.polymarket.com"
        self.registry = {}
        if not os.path.exists(FOLDER_NAME): os.makedirs(FOLDER_NAME)

    async def fetch(self, session, url, params=None):
        try:
            async with session.get(url, params=params, timeout=15) as resp:
                return await resp.json() if resp.status == 200 else None
        except: return None

    async def get_deep_closed_positions(self, session, wallet):
        """Paging Engine: Drills down to the very first bet ever made by the user."""
        all_closed = []
        offset = 0
        limit = 100
        while True:
            data = await self.fetch(session, f"{self.base_data}/closed-positions", 
                                    {"user": wallet, "limit": limit, "offset": offset})
            if not data: break
            all_closed.extend(data)
            if len(data) < limit: break # Reached the end of history
            offset += limit
        return all_closed

    async def sync_whale_data(self, session, wallet, name):
        if wallet in self.registry: return
        
        # Parallel Fetch: Active + Deep Closed
        active_task = self.fetch(session, f"{self.base_data}/positions", {"user": wallet})
        closed_task = self.get_deep_closed_positions(session, wallet)
        
        active, closed = await asyncio.gather(active_task, closed_task)
        
        self.registry[wallet] = {
            "name": name or "Anon",
            "portfolio": {"active": active or [], "closed": closed or []}
        }

    async def run_mission(self):
        print(f"[*] ARCHITECT MODE: Deep-Diving Query '{self.query.upper()}'")
        async with aiohttp.ClientSession() as session:
            # 1. Discovery
            search = await self.fetch(session, f"{self.base_gamma}/public-search", {"q": self.query, "limit": MAX_EVENTS})
            events = [e for e in search.get("events", []) if self.query in e['title'].lower()] if search else []
            
            for event in events:
                print(f"  > Scoping Market: {event['title'][:60]}...")
                details = await self.fetch(session, f"{self.base_gamma}/events/slug/{event['slug']}")
                if not details: continue

                for m in details.get("markets", []):
                    # Pull all holders for relevance
                    holders_data = await self.fetch(session, f"{self.base_data}/holders", {"market": m['conditionId'], "limit": 100})
                    if not holders_data: continue
                    
                    tasks = [self.sync_whale_data(session, h['proxyWallet'], h.get('name')) 
                             for h in holders_data[0].get("holders", []) if h.get('proxyWallet')]
                    await asyncio.gather(*tasks)

        self.generate_split_report()

    def generate_split_report(self):
        print(f"[*] FINANCIAL AUDIT MODE: Calculating true USDC exposure...")
        active_results = []
        closed_results = []

        for wallet, data in self.registry.items():
            port = data['portfolio']
            active, closed = port['active'], port['closed']
            
            # --- 1. SELECTION LOGIC (Thresholding on Dollars, not Shares) ---
            # Active Check: API provides 'initialValue' directly as USDC spent.
            high_val_active = [b for b in active if b.get('initialValue', 0) >= VAL_THRESHOLD]
            
            # Closed Check: USDC spent = totalBought (shares) * avgPrice (cost per share)
            high_val_closed = [b for b in closed if (b.get('totalBought', 0) * b.get('avgPrice', 0)) >= VAL_THRESHOLD]

            if not (high_val_active or high_val_closed) or (len(active) + len(closed)) < COUNT_THRESHOLD:
                continue

            # --- 2. DISPLAY LOGIC (USDC Focused) ---
            for b in active:
                true_cost = b.get('initialValue', 0)
                if true_cost >= VAL_THRESHOLD and self.query in f"{b.get('title','')} {b.get('slug','')}".lower():
                    active_results.append({
                        "Whale_Name": data['name'][:15],
                        "Full_Proxy_Wallet": wallet,
                        "Market": b.get('title', 'N/A')[:45],
                        "USDC_Spent": f"${true_cost:,.2f}", # The actual money on the table
                        "Shares": f"{b.get('size', 0):,.0f}"
                    })

            for b in closed:
                # Calculation: Shares * Average Price Paid
                true_cost = b.get('totalBought', 0) * b.get('avgPrice', 0)
                if true_cost >= VAL_THRESHOLD and self.query in f"{b.get('title','')} {b.get('slug','')}".lower():
                    closed_results.append({
                        "Whale_Name": data['name'][:15],
                        "Full_Proxy_Wallet": wallet,
                        "Market": b.get('title', 'N/A')[:45],
                        "USDC_Invested": f"${true_cost:,.2f}",
                        "Profit_Loss": f"${b.get('realizedPnl', 0):,.2f}"
                    })

        # --- 3. THE TEXT IDENTIFIER (Analyst Separator) ---
        report_path = f"FINAL_AUDITED_REPORT_{self.query.upper()}.txt"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(f"=== AUDITED WHALE SPECIALIST REPORT: {self.query.upper()} ===\n")
            f.write(f"Logic: Threshold applies only to USDC Invested (Shares * Price >= ${VAL_THRESHOLD})\n\n")

            f.write(">>> [START_ACTIVE_BETS_SECTION] <<<\n")
            if active_results:
                f.write(pd.DataFrame(active_results).to_string(index=False))
            else:
                f.write("NULL - No active bets met the USDC threshold.")
            
            f.write("\n\n>>> [START_CLOSED_BETS_SECTION] <<<\n")
            if closed_results:
                f.write(pd.DataFrame(closed_results).to_string(index=False))
            else:
                f.write("NULL - No closed bets met the USDC threshold.")

        print(f"[!] FINANCIAL AUDIT COMPLETE: {report_path}")
if __name__ == "__main__":
    architect = PolymarketDeepArchitect(SEARCH_QUERY)
    asyncio.run(architect.run_mission())