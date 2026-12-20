# WhisperBot for Discord

[![License](https://img.shields.io/npm/l/express.svg)](https://github.com/CalvinKotval/dc_roleselector/blob/master/LICENSE)
[![Donate](https://img.shields.io/badge/Donate-PayPal-blue.svg?style=flat&logo=paypal)](https://www.paypal.com/donate/?hosted_button_id=TYXMT8NWGKPV2&item_name=WhisperBot)


## Functionality
* Create messages and assign roles based on user reactions to message
* Show a live, numbered game queue with `/game`.

## Game queues
Type `/game`, choose a game and send the command. For example,
`/game name:Valorant` opens five spots. The command does not ping a role.
Normal role mentions never start a queue.

Choose `/game name:Party Games` (alias `party`) for an unlimited roster.
Everyone joins in order with no waitlist. Above 50 players, Previous and Next
change the page shown in chat for everyone.

Search by title or nickname (for example `cs2`). Discord displays up to
25 suggestions at a time, with the party size and mode beside each title.
Edit [games.txt](bot/games.txt) to change the defaults. Each line uses
`Game | Players | Mode | Optional comma-separated aliases`. Use 1–99 players or `unlimited`.
Restart the bot to reload the list. Existing queues retain their sizes.

The 100 starting picks are curated for group play, informed by
[SteamDB activity](https://steamdb.info/charts/). Counts refer to one team,
party or private group. Flexible games use suggested group sizes.
Examples of published formats include [Valorant](https://playvalorant.com/en-us/platform-selection/),
[Marvel Rivals](https://www.marvelrivals.com/steam/) and
[R.E.P.O.](https://store.steampowered.com/app/3241660/REPO/).

React with ✅ on **the bot's reply** to join, including if you started the
queue. Remove your reaction to leave. Players join in reaction order.
Once full, the first person waiting takes the next open spot. Rejoining
puts you at the end. The reply shows up to 30 waiting players and counts
any others. Delete the bot's reply to end the queue.

Enable Message Content and Server Members intents for the bot in Discord.
In the channel, allow View Channel, Send Messages, Embed Links, Read Message
History and Add Reactions. For threads also allow Send Messages in Threads.
Keep `files/queues.json` across restarts. Reactions changed while the bot
is offline may be missed.

Run the offline tests from the repository root with
`PYTHONPATH=bot python -m unittest discover -s tests` on Linux/macOS.
In PowerShell set `$env:PYTHONPATH='bot'` first, then run
`python -m unittest discover -s tests`.

## Commands
* /ping - sends message back to say it's working
* /roles - prints reaction object
* /clear_roles - clears all role-reaction relationships
* /create_role - creates a message with role-reaction inputs
* /edit_role - edits a given message with role-reaction inputs
* /add_role - adds to given message with role-reaction inputs  

Format for roles input: role1, reaction1, role2, reaction2, ...

## Setting up the bot
* add `.env` to root directory 
* put `BOT_TOKEN="<your token>"` into `.env`

## Running the bot (requires python3 and pip3)
* Linux/Mac: ./prod.sh
* Windows: .\prod.bat (or double click prod.bat)
  * pip install -r requirements.txt
  * python bot/bot.py

## Running the bot with watch changes (requires python3, pip3, nodejs, and npm)
* Linux/Mac: ./dev.sh
* Windows: .\dev.bat
  * pip install -r requirements.txt
  * npm install (may have to run `npm install -g nodemon` manually)

## Running the bot using Docker Compose
* `git clone https://github.com/iangioffre/WhisperBot.git`
* `docker build -t whisper-bot WhisperBot`
```yaml
version: "3.9"
services:
  # WhisperBot - Discord bot to run WhisperBot
  whisper-bot:
    container_name: whisper-bot
    image: whisper-bot
    environment:
      BOT_TOKEN: $DISCORD_BOT_TOKEN
    restart: unless-stopped
    volumes: 
      - path/to/folder/containing/json:/usr/src/app/files
```
