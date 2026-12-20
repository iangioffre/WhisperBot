import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

from game_queue import GameQueues, JOIN, roster
from games import GAMES, suggestions


class QueueTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "queues.json"
        self.bot = Mock()
        self.cog = GameQueues(self.bot, self.path)
        self.reply = NS(id=123, edit=AsyncMock(), add_reaction=AsyncMock())
        self.bot.get_partial_messageable.return_value.get_partial_message.return_value = self.reply
        self.interaction = NS(response=NS(send_message=AsyncMock()),
                              original_response=AsyncMock(return_value=self.reply))
        await self.cog.game.callback(self.cog, self.interaction, "Valorant")

    def event(self, uid, emoji=JOIN, bot=False):
        return NS(channel_id=1, message_id=123, user_id=uid, emoji=emoji, member=NS(bot=bot))

    def test_game_picker(self):
        command = self.cog.game
        self.assertTrue(command.guild_only)
        self.assertEqual([p.name for p in command.parameters], ["name"])
        self.assertEqual(command.name, "game")
        self.assertTrue(command.parameters[0].autocomplete)
        self.assertNotIn("on_message", dict(self.cog.get_listeners()))
        embed = self.interaction.response.send_message.call_args.kwargs["embed"]
        self.assertIn("0/5", embed.title)
        self.assertEqual(embed.description.count("*Open*"), 5)

    async def test_search(self):
        self.assertLessEqual(len(suggestions("")), 25)
        for item in GAMES:
            choices = await self.cog.game_names(self.interaction, item.name)
            self.assertEqual(choices[0].value, item.name)
            self.assertLessEqual(len(choices[0].name), 100)
        self.assertEqual(suggestions("cS2")[0].name, "Counter-Strike 2")
        self.assertEqual(suggestions("craft ii")[0].name, "StarCraft II")
        self.assertEqual(suggestions("no such game"), [])
        await self.cog.game.callback(self.cog, self.interaction, " RL ")
        self.assertEqual(self.cog.queues["123"]["size"], 3)

    async def test_party_games(self):
        await self.cog.game.callback(self.cog, self.interaction, "party")
        queue = self.cog.queues["123"]
        self.assertEqual(queue["game"], "Party Games")
        self.assertIsNone(queue["size"])
        queue["players"] = list(range(1, 51))
        await self.cog.on_raw_reaction_add(self.event(51))
        options = self.reply.edit.call_args.kwargs
        self.assertIn("51 joined", options["embed"].title)
        self.assertNotIn("Waitlist", options["embed"].description)
        self.assertTrue(options["view"].is_persistent())
        click = NS(message=self.reply, response=NS(defer=AsyncMock()))
        await options["view"].turn(click, 1)
        self.assertEqual(self.reply.edit.call_args.kwargs["embed"].description, "51. <@51>")
        await self.cog.on_raw_reaction_remove(self.event(1))
        options = self.reply.edit.call_args.kwargs
        self.assertIsNone(options["view"])
        self.assertIn("50. <@51>", options["embed"].description)

    async def test_unknown_game(self):
        await self.cog.game.callback(self.cog, self.interaction, "Unlisted")
        self.assertTrue(self.interaction.response.send_message.call_args.kwargs["ephemeral"])
        self.interaction.original_response.assert_awaited_once()

    async def test_order_and_promotion(self):
        self.cog.queues["123"]["size"] = 2
        self.reply.add_reaction.assert_awaited_once_with(JOIN)
        add = self.cog.on_raw_reaction_add
        await asyncio.gather(*(add(self.event(i)) for i in (7, 3, 5, 7)))
        self.assertEqual(self.reply.edit.await_count, 3)
        self.assertEqual(self.reply.edit.call_args.kwargs["embed"].description,
                         "1. <@7>\n2. <@3>\n\n**Waitlist (1)**\n1. <@5>")
        restarted = GameQueues(self.bot, self.path)
        await restarted.on_raw_reaction_remove(self.event(7))
        self.assertEqual(self.reply.edit.call_args.kwargs["embed"].description,
                         "1. <@3>\n2. <@5>")
        await restarted.on_raw_reaction_add(self.event(7))
        self.assertEqual(restarted.queues["123"]["players"], [3, 5, 7])

    async def test_ignore_unrelated_reactions(self):
        other = self.event(9)
        other.message_id = 44
        for event in (other, self.event(1, bot=True), self.event(2, "🎮")):
            await self.cog.on_raw_reaction_add(event)
        self.reply.edit.assert_not_awaited()

    async def test_clear_and_delete(self):
        await self.cog.on_raw_reaction_add(self.event(7))
        await self.cog.on_raw_reaction_clear(NS(message_id=123, channel_id=1))
        self.assertEqual(self.cog.queues["123"]["players"], [])
        await self.cog.on_raw_message_delete(NS(message_id=123))
        self.assertEqual(GameQueues(self.bot, self.path).queues, {})

    def test_large_roster(self):
        embed = roster("Game", 99, list(range(10**19, 10**19+200)))
        self.assertLessEqual(len(embed.description), 4096)
