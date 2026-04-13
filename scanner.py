import requests
import time
import datetime
from config import API_TOKEN

URL = "https://prod-api.lzt.market/battlenet"

HEADERS = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Accept": "application/json"
}

seen_accounts = set()


OW2_LAUNCH = datetime.datetime(2022, 10, 4)


def detect_ow1(acc, transactions, transactions_raw):
    """
    Marks OW1 = True only if the account has a transaction where:
      - title is exactly "Overwatch" (the game purchase)
      - date is before October 4, 2022 (OW2 launch date)
    """
    for t in transactions_raw:
        title = (t.get("productTitle") or "").strip()
        raw_date = t.get("date")

        if title.lower() != "overwatch":
            continue

        if not raw_date:
            continue

        try:
            tx_dt = datetime.datetime.fromtimestamp(int(raw_date))
        except Exception:
            continue

        if tx_dt < OW2_LAUNCH:
            return True

    return False


def scan_accounts(filters):
    """
    Supported filters (dict):
      coins                - minimum OW Coins (XWC)
      credits              - minimum Credits (XWB)
      prisms               - minimum Prisms (XWG)
      cp                   - minimum Competitive Points (XWE)
      legacy_cp            - minimum Legacy CP (XWF)
      phone                - require phone linked (bool)
      require_transactions - require at least one transaction (bool)
      transaction_search   - keyword to match inside transaction titles (str)
      require_ow1          - require Overwatch 1 ownership (bool)
    """
    page = 1

    # Convert last_activity_before date to Unix timestamp for the API
    last_activity_before = filters.get("last_activity_before", "").strip()
    last_activity_ts = None
    if last_activity_before:
        try:
            cutoff_dt = datetime.datetime.strptime(last_activity_before, "%Y-%m-%d")
            last_activity_ts = int(cutoff_dt.timestamp())
        except ValueError:
            pass

    while True:
        params = {
            "page": page,
            "pmin": filters.get("price_min", 0),
            "pmax": filters.get("price_max", 1000),
            "order_by": "price_to_up"
        }

        # Pass to LZT API directly so it filters server-side
        if last_activity_ts:
            params["last_activity_to"] = last_activity_ts

        try:
            r = requests.get(URL, headers=HEADERS, params=params, timeout=30)
        except Exception as e:
            print(f"[Scanner] Request error: {e}")
            break

        if r.status_code == 429:
            retry_after = int(r.headers.get("Retry-After", 5))
            print(f"[Scanner] Rate limited by LZT API. Waiting {retry_after}s...")
            time.sleep(retry_after)
            continue

        if r.status_code != 200:
            print(f"[Scanner] Unexpected status {r.status_code}. Stopping.")
            break

        try:
            data = r.json()
        except Exception as e:
            print(f"[Scanner] JSON parse error: {e}")
            break

        accounts = data.get("items", [])
        if not accounts:
            print(f"[Scanner] No more accounts on page {page}. Done.")
            break

        for acc in accounts:
            item_id = acc.get("item_id")
            if item_id is None:
                continue
            if item_id in seen_accounts:
                continue
            seen_accounts.add(item_id)

            # Skip banned or parental-controlled accounts
            if acc.get("battlenetBans"):
                continue
            if acc.get("battlenet_parent_control") == 1:
                continue

            # --- Wallet ---
            wallet_data = {}
            for w in acc.get("battlenetWallets", []):
                code = w.get("code")
                amount = w.get("amount", 0)
                if code:
                    try:
                        wallet_data[code] = int(amount)
                    except (ValueError, TypeError):
                        wallet_data[code] = 0

            coins     = wallet_data.get("XWC", 0)
            credits   = wallet_data.get("XWB", 0)
            prisms    = wallet_data.get("XWG", 0)
            cp        = wallet_data.get("XWE", 0)
            legacy_cp = wallet_data.get("XWF", 0)

            # --- Numeric filters ---
            if coins     < filters.get("coins",     0): continue
            if credits   < filters.get("credits",   0): continue
            if prisms    < filters.get("prisms",    0): continue
            if cp        < filters.get("cp",        0): continue
            if legacy_cp < filters.get("legacy_cp", 0): continue

            # --- Phone filter ---
            phone_linked = bool(acc.get("battlenet_mobile", 0))
            if filters.get("phone", False) and not phone_linked:
                continue

            # --- Transactions ---
            transactions_raw = acc.get("battlenetTransactions", [])
            transactions = []
            for t in transactions_raw:
                title = t.get("productTitle")
                if title:
                    transactions.append(title)
            transactions = list(dict.fromkeys(transactions))  # remove duplicates

            # Filter: require at least one transaction
            if filters.get("require_transactions", False) and not transactions:
                continue

            # Filter: keyword inside transaction titles
            keyword = filters.get("transaction_search", "").strip().lower()
            if keyword:
                if not any(keyword in t.lower() for t in transactions):
                    continue

            # --- Last activity ---
            last_activity_dt = None
            ts = acc.get("battlenet_last_activity")
            if ts:
                try:
                    last_activity_dt = datetime.datetime.fromtimestamp(int(ts))
                    last_activity = last_activity_dt.strftime("%Y-%m-%d")
                except Exception:
                    last_activity = "UNKNOWN"
            else:
                last_activity = "UNKNOWN"

            # Filter: last activity on or before a given date
            last_activity_before = filters.get("last_activity_before", "").strip()
            if last_activity_before:
                try:
                    cutoff_dt = datetime.datetime.strptime(last_activity_before, "%Y-%m-%d")
                    if last_activity_dt is None or last_activity_dt > cutoff_dt:
                        continue
                except ValueError:
                    pass

            # --- OW1 detection ---
            has_ow1 = detect_ow1(acc, transactions, transactions_raw)

            # Filter: require OW1
            if filters.get("require_ow1", False) and not has_ow1:
                continue

            yield {
                "id":            item_id,
                "PRICE":         acc.get("price", 0),
                "COINS":         coins,
                "CREDITS":       credits,
                "PRISMS":        prisms,
                "CP":            cp,
                "LEGACY_CP":     legacy_cp,
                "PHONE":         phone_linked,
                "LAST_ACTIVITY": last_activity,
                "TRANSACTIONS":  transactions,
                "OW1":           has_ow1,
            }

        page += 1
        time.sleep(0.5)