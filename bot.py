import discord
from discord.ext import commands
import threading
import asyncio
import time
from scanner import scan_accounts
from config import DISCORD_TOKEN

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

scan_running = False

filters = {
    "price_min": 0,
    "price_max": 1000,
    "coins": 0,
    "credits": 0,
    "prisms": 0,
    "cp": 0,
    "legacy_cp": 0,
    "require_transactions": False,
    "phone": False,
    "transaction_search": "",
    "require_ow1": False,
    "last_activity_before": "",
}

FILTER_LABELS = {
    "price_min": "Min Price ($)",
    "price_max": "Max Price ($)",
    "coins": "Coins",
    "credits": "Credits",
    "prisms": "Prisms",
    "cp": "CP",
    "legacy_cp": "Legacy CP",
    "require_transactions": "Require Transactions",
    "phone": "Phone Linked",
    "transaction_search": "Transaction Keyword",
    "require_ow1": "Overwatch 1 Only",
    "last_activity_before": "Last Activity Before",
}


def build_embed() -> discord.Embed:
    """Builds the panel embed showing all current filter values."""
    lines = []
    for key, label in FILTER_LABELS.items():
        val = filters[key]
        if isinstance(val, bool):
            lines.append(f"{'✅' if val else '❌'} **{label}**")
        elif isinstance(val, int):
            lines.append(f"🔹 **{label}**: `{val}`")
        else:
            lines.append(f"🔹 **{label}**: `{val or 'Any'}`")

    embed = discord.Embed(
        title="🎮 Overwatch Market Scanner",
        description="\n".join(lines),
        color=discord.Color.blurple()
    )
    embed.set_footer(text="Toggle buttons turn green when active.")
    return embed


# ---------- MODALS ----------

class NumberModal(discord.ui.Modal):
    def __init__(self, title, key, panel_view):
        super().__init__(title=title)
        self.key = key
        self.panel_view = panel_view
        self.value = discord.ui.TextInput(
            label="Enter minimum amount",
            placeholder="0",
            required=True
        )
        self.add_item(self.value)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            filters[self.key] = int(self.value.value)
        except ValueError:
            await interaction.response.send_message("❌ Invalid number.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"✅ **{FILTER_LABELS[self.key]}** set to `{filters[self.key]}`",
            ephemeral=True
        )
        await self.panel_view.refresh()


class TransactionModal(discord.ui.Modal):
    def __init__(self, panel_view):
        super().__init__(title="Transaction Keyword Filter")
        self.panel_view = panel_view
        self.value = discord.ui.TextInput(
            label="Keyword to search in transactions",
            placeholder="Leave empty to clear",
            required=False
        )
        self.add_item(self.value)

    async def on_submit(self, interaction: discord.Interaction):
        filters["transaction_search"] = self.value.value.strip()
        await interaction.response.send_message(
            f"✅ **Transaction Keyword** set to: `{filters['transaction_search'] or 'Any'}`",
            ephemeral=True
        )
        await self.panel_view.refresh()


class PriceModal(discord.ui.Modal):
    def __init__(self, panel_view):
        super().__init__(title="Set Price Range")
        self.panel_view = panel_view
        self.price_min = discord.ui.TextInput(
            label="Min Price ($)",
            placeholder="0",
            required=True,
            max_length=6
        )
        self.price_max = discord.ui.TextInput(
            label="Max Price ($)",
            placeholder="1000",
            required=True,
            max_length=6
        )
        self.add_item(self.price_min)
        self.add_item(self.price_max)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            pmin = float(self.price_min.value.replace(",", "."))
            pmax = float(self.price_max.value.replace(",", "."))
        except ValueError:
            await interaction.response.send_message("❌ Invalid values. Use numbers only.", ephemeral=True)
            return
        if pmin > pmax:
            await interaction.response.send_message("❌ Min price cannot be greater than max price.", ephemeral=True)
            return
        filters["price_min"] = pmin
        filters["price_max"] = pmax
        await interaction.response.send_message(
            f"✅ Price range set to **${pmin}** – **${pmax}**",
            ephemeral=True
        )
        await self.panel_view.refresh()


class LastActivityModal(discord.ui.Modal):
    def __init__(self, panel_view):
        super().__init__(title="Last Activity Before")
        self.panel_view = panel_view
        self.value = discord.ui.TextInput(
            label="Date (YYYY-MM-DD)",
            placeholder="ex: 2022-10-04 — leave empty to clear",
            required=False,
            max_length=10
        )
        self.add_item(self.value)

    async def on_submit(self, interaction: discord.Interaction):
        import datetime
        raw = self.value.value.strip()
        if not raw:
            filters["last_activity_before"] = ""
            await interaction.response.send_message("✅ **Last Activity Before** filter cleared.", ephemeral=True)
            await self.panel_view.refresh()
            return
        try:
            datetime.datetime.strptime(raw, "%Y-%m-%d")
            filters["last_activity_before"] = raw
            await interaction.response.send_message(
                f"✅ **Last Activity Before** set to `{raw}`\nAccounts with last activity on or before this date will be returned.",
                ephemeral=True
            )
        except ValueError:
            await interaction.response.send_message(
                "❌ Invalid date format. Use **YYYY-MM-DD** (ex: `2022-10-04`)",
                ephemeral=True
            )
            return
        await self.panel_view.refresh()




class ControlPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.panel_message: discord.Message | None = None

    async def refresh(self):
        """Updates the panel embed and button styles to reflect current filter state."""
        if self.panel_message:
            self._update_toggle_styles()
            try:
                await self.panel_message.edit(embed=build_embed(), view=self)
            except Exception:
                pass

    def _update_toggle_styles(self):
        """Sets toggle buttons green when ON, gray when OFF."""
        toggle_map = {
            "Transactions":  "require_transactions",
            "Phone Linked":  "phone",
            "⚔️ OW1 Only":  "require_ow1",
        }
        for child in self.children:
            if isinstance(child, discord.ui.Button) and child.label in toggle_map:
                key = toggle_map[child.label]
                child.style = (
                    discord.ButtonStyle.green if filters[key]
                    else discord.ButtonStyle.gray
                )

    # --- Row 0: Wallet filters ---

    @discord.ui.button(label="Min Coins", style=discord.ButtonStyle.blurple, row=0)
    async def coins(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(NumberModal("Set Min Coins", "coins", self))

    @discord.ui.button(label="Min Credits", style=discord.ButtonStyle.blurple, row=0)
    async def credits(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(NumberModal("Set Min Credits", "credits", self))

    @discord.ui.button(label="Min Prisms", style=discord.ButtonStyle.blurple, row=0)
    async def prisms(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(NumberModal("Set Min Prisms", "prisms", self))

    @discord.ui.button(label="Min CP", style=discord.ButtonStyle.blurple, row=0)
    async def cp(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(NumberModal("Set Min CP", "cp", self))

    @discord.ui.button(label="Min Legacy CP", style=discord.ButtonStyle.blurple, row=0)
    async def legacy(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(NumberModal("Set Min Legacy CP", "legacy_cp", self))

    # --- Row 1: Toggle + extra filters ---

    @discord.ui.button(label="💲 Price Range", style=discord.ButtonStyle.blurple, row=1)
    async def price_range(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(PriceModal(self))

    @discord.ui.button(label="Transactions", style=discord.ButtonStyle.gray, row=1)
    async def toggle_transactions(self, interaction: discord.Interaction, button: discord.ui.Button):
        filters["require_transactions"] = not filters["require_transactions"]
        state = "✅ ON" if filters["require_transactions"] else "❌ OFF"
        await interaction.response.send_message(f"Require Transactions: **{state}**", ephemeral=True)
        await self.refresh()

    @discord.ui.button(label="Transaction Keyword", style=discord.ButtonStyle.blurple, row=1)
    async def transaction_keyword(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(TransactionModal(self))

    @discord.ui.button(label="Phone Linked", style=discord.ButtonStyle.gray, row=1)
    async def toggle_phone(self, interaction: discord.Interaction, button: discord.ui.Button):
        filters["phone"] = not filters["phone"]
        state = "✅ ON" if filters["phone"] else "❌ OFF"
        await interaction.response.send_message(f"Phone Linked: **{state}**", ephemeral=True)
        await self.refresh()

    @discord.ui.button(label="⚔️ OW1 Only", style=discord.ButtonStyle.gray, row=1)
    async def toggle_ow1(self, interaction: discord.Interaction, button: discord.ui.Button):
        filters["require_ow1"] = not filters["require_ow1"]
        state = "✅ ON" if filters["require_ow1"] else "❌ OFF"
        await interaction.response.send_message(f"Overwatch 1 Only: **{state}**", ephemeral=True)
        await self.refresh()

    # --- Row 2: Date + scan controls ---

    @discord.ui.button(label="📅 Last Activity Before", style=discord.ButtonStyle.blurple, row=2)
    async def last_activity_before(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LastActivityModal(self))

    @discord.ui.button(label="▶ Start Scan", style=discord.ButtonStyle.green, row=2)
    async def start_scan(self, interaction: discord.Interaction, button: discord.ui.Button):
        global scan_running
        if scan_running:
            await interaction.response.send_message("⚠️ Scan already running.", ephemeral=True)
            return

        scan_running = True
        await interaction.response.send_message("✅ Scan started!", ephemeral=True)

        progress_msg = await interaction.channel.send("🔍 **Scanning...**\nAccounts found: `0`")

        file_name = "scan_results.txt"
        found = 0

        PROGRESS_UPDATE_INTERVAL = 5.0
        last_update_time = [time.monotonic()]

        def schedule_edit(content: str):
            asyncio.run_coroutine_threadsafe(
                progress_msg.edit(content=content),
                bot.loop
            )

        def run_scan():
            nonlocal found
            global scan_running

            with open(file_name, "w", encoding="utf-8") as f:
                f.write("OVERWATCH ACCOUNT SCAN RESULTS\n")
                f.write(f"Filters: {filters}\n\n")

                for acc in scan_accounts(filters):
                    if not scan_running:
                        break

                    ow1_tag = "✔" if acc.get("OW1") else "✘"
                    line = (
                        f"PRICE:${acc.get('PRICE', 0)} | "
                        f"COINS:{acc.get('COINS', 0)} | "
                        f"CREDITS:{acc.get('CREDITS', 0)} | "
                        f"PRISMS:{acc.get('PRISMS', 0)} | "
                        f"CP:{acc.get('CP', 0)} | "
                        f"LEGACY_CP:{acc.get('LEGACY_CP', 0)} | "
                        f"PHONE:{acc.get('PHONE', False)} | "
                        f"OW1:{ow1_tag} | "
                        f"LAST_ACTIVITY:{acc.get('LAST_ACTIVITY', 'unknown')}"
                    )

                    if acc.get("TRANSACTIONS"):
                        line += f" | TRANSACTIONS:[{', '.join(acc['TRANSACTIONS'])}]"

                    line += f" | https://lzt.market/{acc['id']}"

                    f.write(line + "\n")
                    f.flush()
                    found += 1

                    now = time.monotonic()
                    if now - last_update_time[0] >= PROGRESS_UPDATE_INTERVAL:
                        last_update_time[0] = now
                        schedule_edit(f"🔍 **Scanning...**\nAccounts found: `{found}`")

            scan_running = False
            status = "✅ Scan finished" if found > 0 else "⚠️ Scan finished — no accounts matched the filters"
            schedule_edit(f"{status}\nAccounts found: `{found}`")

            if found > 0:
                asyncio.run_coroutine_threadsafe(
                    progress_msg.channel.send(file=discord.File(file_name)),
                    bot.loop
                )

        thread = threading.Thread(target=run_scan, daemon=True)
        thread.start()

    @discord.ui.button(label="⏹ Stop Scan", style=discord.ButtonStyle.red, row=2)
    async def stop_scan(self, interaction: discord.Interaction, button: discord.ui.Button):
        global scan_running
        if not scan_running:
            await interaction.response.send_message("ℹ️ No scan is currently running.", ephemeral=True)
            return
        scan_running = False
        await interaction.response.send_message("🛑 Scan stopped.", ephemeral=True)

    @discord.ui.button(label="🔄 Reset Filters", style=discord.ButtonStyle.danger, row=2)
    async def reset_filters(self, interaction: discord.Interaction, button: discord.ui.Button):
        filters.update({
            "price_min": 0, "price_max": 1000,
            "coins": 0, "credits": 0, "prisms": 0, "cp": 0, "legacy_cp": 0,
            "require_transactions": False, "phone": False,
            "transaction_search": "", "require_ow1": False,
            "last_activity_before": "",
        })
        await interaction.response.send_message("🔄 All filters reset.", ephemeral=True)
        await self.refresh()


# ---------- BOT COMMANDS ----------

@bot.command()
async def panel(ctx):
    view = ControlPanel()
    msg = await ctx.send(embed=build_embed(), view=view)
    view.panel_message = msg


@bot.event
async def on_ready():
    print(f"Bot online: {bot.user}")


bot.run(DISCORD_TOKEN.strip())