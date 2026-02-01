


import requests
import json
import os

def save_holders_to_subfolder(data, market_id, folder_name="Polymarket_Data"):
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)
        print(f"Created folder: {folder_name}")

    file_path = os.path.join(folder_name, f"holders_market_{market_id}.txt")

    try:
        with open(file_path, "w", encoding="utf-8") as f:
            for token_entry in data:
                for holder in token_entry.get("holders", []):
                    # [cite_start]Uses your priority logic: name -> pseudonym -> N/A [cite: 4]
                    name = holder.get("name") or holder.get("pseudonym") or "N/A"
                    wallet = holder.get("proxyWallet", "N/A")
                    
                    f.write(f"name: {name}\n")
                    f.write(f"proxywallet: {wallet}\n")
                    f.write(f"link to profile: https://polymarket.com/profile/{wallet}\n")
                    f.write("-" * 30 + "\n")
        
        print(f"Success! Data saved to: {file_path}")
    except Exception as e:
        print(f"Error saving: {e}")

def fetch_polymarket_event_holders(slug):
    # 1. Fetch event by slug
    print(f"--- Fetching Event: {slug} ---")
    gamma_url = f"https://gamma-api.polymarket.com/events/slug/{slug}"
    
    try:
        response = requests.get(gamma_url)
        response.raise_for_status()
        event_data = response.json()

        # 2. Extract all Market IDs and Questions into an array
        markets_list = []
        if "markets" in event_data:
            for m in event_data["markets"]:
                markets_list.append({
                    "id": m.get("id"),
                    "question": m.get("question"),
                    "conditionId": m.get("conditionId")
                })
        
        if not markets_list:
            print("No markets found for this slug.")
            return

        # Debug print the array as requested
        print("\n[DEBUG] Markets Found:", json.dumps(markets_list, indent=2))

        # 3. Interactively ask the user
        print("\nAvailable Markets in this Event:")
        for idx, market in enumerate(markets_list):
            print(f"[{idx}] (ID: {market['id']}) - {market['question']}")

        choice = input("\nEnter the index number of the market you are interested in (or 'q' to quit): ")
        
        # Decide on Keyword 'q' to exit
        if choice.lower() == 'q':
            print("Exiting...")
            return

        selected_index = int(choice)
        selected_market = markets_list[selected_index]
        cond_id = selected_market["conditionId"]
        market_id = selected_market["id"]

        # 4. Fetch top holders using specific conditionId
        print(f"\nFetching top 20 holders for Market: {selected_market['question']}...")
        data_api_url = f"https://data-api.polymarket.com/holders?limit=20&minBalance=1&market={cond_id}"
        
        holders_response = requests.get(data_api_url)
        holders_response.raise_for_status()
        holders_data = holders_response.json()

        # 5. Save info
        save_holders_to_subfolder(holders_data, market_id)

    except (requests.exceptions.RequestException, ValueError, IndexError) as e:
        print(f"Error: {e}. Please ensure you enter a valid index.")

if __name__ == "__main__":
    # Example slug
    target_slug = "us-strikes-iran-by"
    fetch_polymarket_event_holders(target_slug)