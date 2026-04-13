# 🎮 Overwatch Market Scanner

A Discord bot that scans [LZT Market](https://lzt.market) for Battle.net / Overwatch accounts, applying customizable filters and delivering results directly in your server.

---

## 📋 Features

- Scans LZT Market's Battle.net listings in real time
- Filters by wallet balances (Coins, Credits, Prisms, CP, Legacy CP)
- Filters by phone linked, transactions presence, and transaction keyword
- Interactive control panel with Discord buttons and modals
- Rate-limit safe: throttled progress updates to avoid Discord 429 errors
- Auto-handles LZT API rate limits with `Retry-After` support
- Results exported to a `.txt` file and sent directly to the channel

---

## 📁 Project Structure

```
├── bot.py          # Discord bot — control panel, commands, scan runner
├── scanner.py      # LZT Market API scraper with filter logic
├── filters.py      # Wallet code constants (XWC, XWB, etc.)
├── config.py       # Tokens and price range config (not included)
└── README.md
```

---

## ⚙️ Configuration

Create a `config.py` file in the project root with the following variables:

```python
DISCORD_TOKEN = "your_discord_bot_token"
API_TOKEN     = "your_lzt_market_api_token"
PRICE_MIN     = 0       # Minimum account price (USD)
PRICE_MAX     = 100     # Maximum account price (USD)
```

---

## 🚀 Installation

**Requirements:** Python 3.10+

```bash
# Clone the repository
git clone https://github.com/your-user/lzt-scanner.git
cd lzt-scanner

# Install dependencies
pip install discord.py requests

# Add your config.py (see above), then run:
python bot.py
```

---

## 🤖 Usage

In any Discord channel the bot has access to, run:

```
!panel
```

This opens the interactive control panel:

| Button | Description |
|---|---|
| **Set Min Coins** | Minimum OW Coins (XWC) |
| **Set Min Credits** | Minimum Credits (XWB) |
| **Set Min Prisms** | Minimum Prisms (XWG) |
| **Set Min CP** | Minimum Competitive Points (XWE) |
| **Set Min Legacy CP** | Minimum Legacy Competitive Points (XWF) |
| **Toggle Transactions Filter** | Require at least one transaction on the account |
| **Filter Transactions** | Search for a keyword inside transaction titles |
| **Toggle Phone Filter** | Require phone number linked to the account |
| **📋 Show Filters** | Display all currently active filters |
| **▶ Start Scan** | Begin scanning with the current filters |
| **⏹ Stop Scan** | Interrupt a running scan |

When the scan finishes, the bot will send a `scan_results.txt` file to the channel with all matched accounts, including price, wallet balances, phone status, last activity date, and a direct link to each listing.

---

## 🔍 Wallet Currency Codes

| Code | Currency |
|---|---|
| `XWC` | Overwatch Coins |
| `XWB` | Credits |
| `XWG` | Prisms |
| `XWE` | Competitive Points |
| `XWF` | Legacy Competitive Points |

---

## 📄 Output Format

Each line in the result file follows this format:

```
PRICE:$5 | COINS:500 | CREDITS:0 | PRISMS:0 | CP:100 | LEGACY_CP:0 | PHONE:True | LAST_ACTIVITY:2024-11-03 | TRANSACTIONS:[Overwatch 2 - Kiriko, ...] | https://lzt.market/12345678
```

---

## ⚠️ Disclaimer

This project is intended for personal and educational use only. Make sure to comply with [LZT Market's Terms of Service](https://lzt.market) and Discord's [Terms of Service](https://discord.com/terms) when using this bot.