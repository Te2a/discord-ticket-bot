import os
import random
import discord
import time
from collections import defaultdict, deque
from discord import app_commands
from dotenv import load_dotenv
import sqlite3

DB_FILE = "bot.db"

load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')

client = discord.Client(intents=discord.Intents.default())
tree = app_commands.CommandTree(client)

WINDOW = 5 # Seconds
LIMIT = 5 # Messages within the window
recent = defaultdict(deque)

def db_init():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            guild_id INTEGER PRIMARY KEY,
            staff_role_id INTEGER,
            manager_role_id INTEGER
        );
        
        CREATE TABLE IF NOT EXISTS tickets (
            owner_id INTEGER NOT NULL,
            guild_id INTEGER NOT NULL,
            channel_id INTEGER NOT NULL UNIQUE,
            PRIMARY KEY (guild_id, owner_id)
        );
    """)

    conn.commit()
    conn.close()

db_init()

def get_staff_role(guild_id):
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("SELECT staff_role_id FROM settings WHERE guild_id = ?", (guild_id,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None

def get_manager_role(guild_id):
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("SELECT manager_role_id FROM settings WHERE guild_id = ?", (guild_id,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None

def has_ticket(interaction):
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    user_id = interaction.user.id

    cur.execute("SELECT owner_id FROM tickets WHERE owner_id = ? AND guild_id = ?", (user_id, interaction.guild.id))
    row = cur.fetchone()
    conn.close()
    if row:
        return True
    else:
        return False


def is_staff(interaction):
    if interaction.guild is None:
        return False

    if interaction.user.guild_permissions.manage_guild:
        return True

    staff_role_id = get_staff_role(interaction.guild_id)

    if staff_role_id is None:
        return False

    return any(
        role.id == staff_role_id
        for role in interaction.user.roles
    )


def is_manager(interaction):
    if interaction.guild is None:
        return False

    # Server administrators can always configure the bot
    if interaction.user.guild_permissions.manage_guild:
        return True

    manager_role_id = get_manager_role(interaction.guild_id)

    if manager_role_id is None:
        return False

    return any(
        role.id == manager_role_id
        for role in interaction.user.roles
    )

def delete_ticket(guild_id, channel_id):
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    cur.execute("DELETE FROM tickets WHERE guild_id = ? AND channel_id = ?", (guild_id ,channel_id))

    conn.commit()
    conn.close()

@tree.command(name="staff", description="Change staff role id")
async def staff(interaction: discord.Interaction, role: discord.Role):

    if not is_manager(interaction):
        await interaction.response.send_message(
            "You don't have permission to do this.",
            ephemeral=True
        )
        return

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO settings (guild_id, staff_role_id)
        VALUES (?, ?) ON CONFLICT(guild_id)
        DO UPDATE SET staff_role_id = excluded.staff_role_id
        """, (interaction.guild_id, role.id))
    conn.commit()
    conn.close()

    await interaction.response.send_message(
        f"Staff role set to {role.mention}",
        ephemeral=True
    )

@tree.command(name="manager", description="Change manager role id")
async def manager(interaction: discord.Interaction, role: discord.Role):

    if is_manager(interaction) == False:
        await interaction.response.send_message(
            "You don't have permission to do this.",
            ephemeral=True
        )
        return

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO settings (guild_id, manager_role_id)
        VALUES (?, ?) 
        ON CONFLICT(guild_id) DO
        UPDATE SET manager_role_id = excluded.manager_role_id
    """, (interaction.guild_id, role.id))
    conn.commit()
    conn.close()

    await interaction.response.send_message(
        f"Manager role set to {role.mention}", ephemeral=True
    )


@tree.command(name="ping", description="Check if the bot is alive")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message("Pong!")

@tree.command(name="echo", description="Repeat what you say")
async def echo(interaction: discord.Interaction, text: str):
    await interaction.response.send_message(f"You said: {text}")

@tree.command(name="coinflip", description="Flip a coin")
async def coinflip(interaction: discord.Interaction):
    Number = random.randint(0, 1)
    if Number == 0:
        Result = "Heads"
    else:
        Result = "Tails"
    await interaction.response.send_message(f"It's.. {Result}")

@tree.command(name="add", description="Add 2 numbers")
async def add(interaction: discord.Interaction, number1: int, number2: int):
    result = number1 + number2
    await interaction.response.send_message(f"It's {result}")

@tree.command(name="hello", description="Say hello")
async def hello(interaction: discord.Interaction):
    await interaction.response.send_message(f"Hello! {interaction.user.mention}")

@tree.command(name="ticket", description="Open a support ticket")
async def ticket(interaction: discord.Interaction):
    guild = interaction.guild

    if guild is None:
        await interaction.response.send_message(
            "Use this in a server", ephemeral=True
        )
        return

    if has_ticket(interaction):
        conn = sqlite3.connect(DB_FILE)
        cur = conn.cursor()

        cur.execute("SELECT channel_id FROM tickets WHERE guild_id = ? AND owner_id = ?", (guild.id, interaction.user.id))
        row = cur.fetchone()
        conn.close()
        if row:
            channel_id = row[0]
            channel = guild.get_channel(channel_id)
            if channel is not None:
                await interaction.response.send_message(f"You already have an active ticket.", ephemeral=True)
                return
            delete_ticket(guild.id, channel_id)

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        interaction.user: discord.PermissionOverwrite(
            view_channel=True, send_messages=True
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True, send_messages=True
        ),
    }

    staff_role_id = get_staff_role(interaction.guild_id)
    staff_role = guild.get_role(staff_role_id) if staff_role_id else None

    if staff_role:
        overwrites[staff_role] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True
        )

    channel = await guild.create_text_channel(
        f"ticket-{interaction.user.name}",
        overwrites=overwrites
    )

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    cur.execute("INSERT INTO tickets (guild_id, owner_id, channel_id) VALUES (?, ?, ?) ", (interaction.guild.id, interaction.user.id, channel.id))

    conn.commit()
    conn.close()

    await interaction.response.send_message(
        f"Ticket created: {channel.mention}",
        ephemeral=True
    )

@tree.command(name="close", description="Close the ticket")
async def close(interaction: discord.Interaction):
    guild = interaction.guild

    if guild is None:
        await interaction.response.send_message(
            "Use this in a server", ephemeral=True
        )
        return

    interaction_channel_id = interaction.channel.id

    owner_id = None
    user_id = interaction.user.id

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    cur.execute("SELECT owner_id FROM tickets WHERE guild_id = ? AND channel_id = ?", (guild.id, interaction_channel_id))
    row = cur.fetchone()
    owner_id = row[0] if row else None

    conn.close()

    if owner_id is None:
        await interaction.response.send_message("This isn't a ticket channel.", ephemeral=True)
        return

    if user_id != owner_id and not is_staff(interaction):
        await interaction.response.send_message("Only the ticket owner or staff can close this ticket.", ephemeral=True)
        return

    channel = interaction.channel
    await interaction.response.send_message(
        "Closing the ticket..",
        ephemeral=True
    )

    try:
        await channel.delete(reason=f"Ticket closed by {interaction.user}")
    except discord.Forbidden:
        await interaction.followup.send("I don't have permission to delete this channel.", ephemeral=True)
        return

    delete_ticket(guild.id, interaction_channel_id)

@client.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    now = time.monotonic()
    times = recent[message.author.id]
    times.append(now)

    while times and now - times[0] > WINDOW:
        times.popleft()

    if len(times) > LIMIT:
        await message.channel.send(f"{message.author.mention} has sent too many messages too quickly")
        times.clear()

@client.event
async def on_ready():
    synced = await tree.sync()
    print("Synced:", [command.name for command in synced])
    print(f"Logged in as {client.user}")


client.run(TOKEN)