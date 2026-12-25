# Discord Ticket Bot

A Discord bot built with discord.py that handles support tickets and
simple moderation, with settings saved per server.

## Features
- `/ticket` opens a private channel visible to the user, staff and the bot
- `/close` closes a ticket (ticket owner or staff only)
- `/staff` and `/manager` set the staff and manager roles per server (stored in SQLite). Members with Manage Server, or the manager role, can run them
- Basic spam detection that warns users sending too many messages quickly
- Small utility commands: `/ping`, `/echo`, `/hello`, `/add`, `/coinflip`

## Setup
1. Install Python 3 and run `pip install discord.py python-dotenv`
2. Create a bot in the Discord Developer Portal and copy its token
3. Copy `example.env` to `.env` and put your token in it
4. Invite the bot with the `bot` and `applications.commands` scopes and the
   Manage Channels permission
5. Run `python Main.py`

## How it works
- Server settings (staff and manager roles) live in SQLite (`bot.db`) and are saved with an upsert
- Open tickets live in a `tickets` table in the same database, one row per ticket, keyed by server and ticket owner, so each user can have one open ticket per server
- A row is added when `/ticket` creates the channel and removed when `/close` deletes it

## Known limitations
- The spam detector only warns, it doesn't time users out
- Spam tracking is kept in memory, so it resets when the bot restarts
- No ticket transcript or log is kept when a ticket is closed

## Project history
Started as a ping command, then added tickets, JSON saving, per-server
settings in SQLite, and staff permissions. Later moved tickets from a JSON
file into SQLite so they work per server.
