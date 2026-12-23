Remove-Item -Recurse -Force .git
Remove-Item -Recurse -Force .gitRemove-Item -Recurse -Force .gitRemove-Item -Recurse -Force .gitimport os
import random
import discord
import json
import time
from collections import defaultdict, deque
from discord import app_commands
from dotenv import load_dotenv
import sqlite3

DATA_FILE = "tickets.json"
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

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            guild_id INTEGER PRIMARY KEY,
            staff_role_id INTEGER,
            manager_role_id INTEGER
        )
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

def load_data():
    try:
        with open(DATA_FILE, "r") as file:
            return json.load(file)
    except FileNotFoundError:
        return {"users": {}}


def save_data(data):
    with open(DATA_FILE, "w") as file:
        json.dump(data, file, indent=4)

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

    data = load_data()

    user_id = str(interaction.user.id)

    if user_id in data["users"]:
        channelid = data["users"][user_id]["ticketID"]
        channel = guild.get_channel(channelid)
        if channel is not None:
            await interaction.response.send_message(
                "You already have an active ticket.",
                ephemeral=True
            )
            return
        else:
            data["users"].pop(user_id)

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

    data["users"][user_id] = {
        "ticketID": channel.id
    }

    save_data(data)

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

    data = load_data()

    channel = interaction.channel

    owner_id = None
    for uid, info in data["users"].items():
        if info["ticketID"] == channel.id:
            owner_id = uid
            break

    if owner_id is None:
        await interaction.response.send_message(
            "This isn't a ticket channel.",
            ephemeral=True
        )
        return

    if str(interaction.user.id) != owner_id and not is_staff(interaction):
        await interaction.response.send_message(
            "Only staff or the ticket owner can close this ticket.",
            ephemeral=True
        )
        return

    await interaction.response.send_message(
        "Ticket closed!",
        ephemeral=True
    )
    await channel.delete(reason=f"Ticket closed by {interaction.user}")

    data["users"].pop(owner_id)
    save_data(data)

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