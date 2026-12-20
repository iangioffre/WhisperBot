"""Live game rosters keyed by the bot's reply ID."""
import asyncio
import json
from pathlib import Path

import discord
from discord.ext import commands

from games import LOOKUP, suggestions

JOIN = "✅"


PAGE_SIZE = 50


def last_page(players):
    return max(0, (len(players) - 1) // PAGE_SIZE)


def roster(game, size, players, page=0):
    if size is None:
        start = page * PAGE_SIZE
        lines = [f"{i}. <@{uid}>" for i, uid in
                 enumerate(players[start:start + PAGE_SIZE], start + 1)]
        embed = discord.Embed(
            title=f"🎮 {game}  ·  {len(players)} joined",
            description="\n".join(lines) or "Be the first to join!",
            color=discord.Color.blurple(),
        )
        pages = last_page(players) + 1
        prefix = f"Page {page + 1}/{pages} • " if pages > 1 else ""
        return embed.set_footer(text=prefix + f"React with {JOIN} to join • Remove it to leave")

    count = min(size, len(players))
    lines = [f"{i+1}. <@{uid}>" for i, uid in enumerate(players[:size])]
    lines.extend(f"{i+1}. *Open*" for i in range(count, size))
    if len(players) > size:
        lines.append(f"\n**Waitlist ({len(players)-size})**")
        for i, uid in enumerate(players[size:size+30], 1):
            lines.append(f"{i}. <@{uid}>")
        if len(players) > size + 30:
            lines.append(f"… and {len(players)-size-30} more")
    embed = discord.Embed(
        title=f"🎮 {game}  ·  {count}/{size}" + ("  ·  Full" if count == size else ""),
        description="\n".join(lines),
        color=discord.Color.green() if count == size else discord.Color.blurple(),
    )
    return embed.set_footer(text=f"React with {JOIN} to join • Remove it to leave")


class RosterPages(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    async def turn(self, interaction, step):
        await interaction.response.defer()
        key = str(interaction.message.id)
        if key not in self.cog.queues:
            return
        async with self.cog.locks.setdefault(key, asyncio.Lock()):
            queue = self.cog.queues.get(key)
            if queue and queue["size"] is None:
                pages = last_page(queue["players"]) + 1
                queue["page"] = (queue.get("page", 0) + step) % pages
                await interaction.message.edit(embed=roster(**queue))

    @discord.ui.button(label="Previous", custom_id="game:previous")
    async def previous(self, interaction, button):
        await self.turn(interaction, -1)

    @discord.ui.button(label="Next", custom_id="game:next")
    async def next_page(self, interaction, button):
        await self.turn(interaction, 1)


class GameQueues(commands.Cog):
    def __init__(self, bot, path=Path("files/queues.json")):
        self.bot = bot
        self.path = path
        self.queues = json.loads(path.read_text()) if path.exists() else {}
        self.locks = {}

    async def cog_load(self):
        self.pages = RosterPages(self)
        self.bot.add_view(self.pages)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.queues))
        temp.replace(self.path)

    def forget(self, key):
        self.locks.pop(key, None)
        if self.queues.pop(key, None) is not None:
            self.save()

    @discord.app_commands.command(name="game", description="Start a game queue in this channel")
    @discord.app_commands.guild_only()
    @discord.app_commands.describe(name="Search for a game by title or nickname")
    async def game(self, interaction: discord.Interaction, name: str):
        selected = LOOKUP.get(name.strip().casefold())
        if selected is None:
            await interaction.response.send_message("Choose a game from the list.", ephemeral=True)
            return
        queue = dict(game=selected.name, size=selected.size, players=[])
        await interaction.response.send_message(embed=roster(**queue),
                                                allowed_mentions=discord.AllowedMentions.none())
        reply = await interaction.original_response()
        self.queues[str(reply.id)] = queue
        self.save()
        await reply.add_reaction(JOIN)

    @game.autocomplete("name")
    async def game_names(self, interaction: discord.Interaction, current: str):
        return [
            discord.app_commands.Choice(
                name=f"{item.name} · {item.size or 'Unlimited'} · {item.mode}", value=item.name
            )
            for item in suggestions(current)
        ]

    async def update(self, event, action):
        key = str(event.message_id)
        if key not in self.queues or str(getattr(event, "emoji", JOIN)) != JOIN:
            return
        # Serialize edits so a slow Discord response cannot overwrite a newer roster.
        async with self.locks.setdefault(key, asyncio.Lock()):
            queue = self.queues.get(key)
            if queue is None:
                return
            players = queue["players"]
            if action == "clear":
                players.clear()
            elif action == "add" and event.user_id not in players:
                players.append(event.user_id)
            elif action == "remove" and event.user_id in players:
                players.remove(event.user_id)
            else:
                return
            if queue["size"] is None:
                queue["page"] = min(queue.get("page", 0), last_page(players))
            self.save()
            channel = self.bot.get_partial_messageable(event.channel_id)
            reply = channel.get_partial_message(event.message_id)
            try:
                view = RosterPages(self) if queue["size"] is None and last_page(players) else None
                await reply.edit(embed=roster(**queue), view=view,
                                 allowed_mentions=discord.AllowedMentions.none())
                if action == "clear":
                    await reply.add_reaction(JOIN)
            except discord.NotFound:
                self.forget(key)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, event):
        if event.member and not event.member.bot:
            await self.update(event, "add")

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, event):
        await self.update(event, "remove")

    @commands.Cog.listener()
    async def on_raw_reaction_clear(self, event):
        await self.update(event, "clear")

    @commands.Cog.listener()
    async def on_raw_reaction_clear_emoji(self, event):
        await self.update(event, "clear")

    @commands.Cog.listener()
    async def on_raw_message_delete(self, event):
        self.forget(str(event.message_id))

    @commands.Cog.listener()
    async def on_raw_bulk_message_delete(self, event):
        for message_id in event.message_ids:
            self.forget(str(message_id))
