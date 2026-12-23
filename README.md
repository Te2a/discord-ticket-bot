# Discord Ticket Bot

A Discord bot built with discord.py that handles support tickets and
simple moderation, with settings saved per server.

## Features
- `/ticket` opens a private channel visible to the user, staff and the bot
- `/close` closes a ticket (ticket owner or staff only)
- `/staff` and `/manager` set the staff and manager roles per server (stored in SQLite)
- Basic spam detection that warns users sending too many messages quickly
- Small utility commands: `/ping`, `/echo`, `/hello`, `/add`, `/coinflip`

## Setup
1. Install Python 3 and run `pip install discord.py python-dotenv`
2. Create a bot in the Discord Developer Portal and copy its token
3. Copy `.env.example` to `.env` and put your token in it
4. Invite the bot with the `bot` and `applications.commands` scopes and the
   Manage Channels permission
5. Run `python Main.py`

## How it works
- Server settings live in SQLite (`bot.db`) and are saved with an upsert
- Open tickets are stored in `tickets.json`

## Known limitations
- Tickets are keyed by user only, so they don't work correctly across
  multiple servers (planned: move them into SQLite keyed by server)
- The spam detector only warns, it doesn't time users out

## Project history
Started as a ping command, then added tickets, JSON saving,
per-server settings in SQLite, and staff permissions.