import discord
from discord import app_commands
import json
import random
import os
import math

TOKEN = os.getenv("2TJiRs8OPWde9vzNXXnDCkeTGgihhGvJ")

if TOKEN is None:
    raise ValueError("Configura la variable de entorno DISCORD_TOKEN.")

ARCHIVO_DATOS = "jugadores.json"

intents = discord.Intents.default()
bot = discord.Client(intents=intents)
tree = app_commands.CommandTree(bot)

# =========================
# UTILIDADES
# =========================

def cargar_datos():
    if os.path.exists(ARCHIVO_DATOS):
        with open(ARCHIVO_DATOS, "r") as f:
            return json.load(f)
    return {}

def guardar_datos(datos):
    with open(ARCHIVO_DATOS, "w") as f:
        json.dump(datos, f, indent=4)

def xp_necesaria(nivel):
    return int(100 * (nivel ** 1.5))

def barra_xp(actual, maxima, tamaño=20):
    progreso = int((actual / maxima) * tamaño)
    return "█" * progreso + "░" * (tamaño - progreso)

# =========================
# BATALLA
# =========================

class BattleView(discord.ui.View):
    def __init__(self, interaction, player_data, enemy_data, enemy_name):
        super().__init__(timeout=60)
        self.owner_id = interaction.user.id
        self.player_data = player_data
        self.enemy_data = enemy_data
        self.enemy_name = enemy_name

        self.p_hp = player_data["hp_max"]
        self.e_hp = enemy_data["hp"]

        self.veneno = False
        self.quemadura = False
        self.congelado = False

        self.log = "¡La batalla comenzó!"

    async def update_message(self, interaction, color=discord.Color.blue(), finished=False):

        embed = discord.Embed(
            title=f"⚔️ {interaction.user.name} vs {self.enemy_name}",
            color=color
        )

        embed.add_field(
            name="Tu HP",
            value=f"{self.p_hp}/{self.player_data['hp_max']}",
            inline=True
        )

        embed.add_field(
            name=f"{self.enemy_name} HP",
            value=f"{self.e_hp}/{self.enemy_data['hp']}",
            inline=True
        )

        embed.add_field(name="Acción", value=self.log, inline=False)

        if finished:
            for item in self.children:
                item.disabled = True
            self.stop()

        await interaction.response.edit_message(embed=embed, view=self)

    async def enemy_turn(self):

        if self.congelado:
            self.congelado = False
            self.log += "\n❄️ El enemigo perdió su turno!"
            return 0

        # daño por estados
        if self.veneno:
            self.e_hp -= 5
            self.log += "\n☠️ Veneno hace 5 daño"

        if self.quemadura:
            self.e_hp -= 7
            self.log += "\n🔥 Quemadura hace 7 daño"

        # evasión
        if random.randint(1, 100) <= self.player_data["evasión"]:
            self.log += "\n🎯 ¡Esquivaste el ataque!"
            return 0

        dmg = random.randint(
            max(0, self.enemy_data["atk"] - 2),
            self.enemy_data["atk"] + 2
        )

        dmg -= self.player_data["defensa"]
        if dmg < 0:
            dmg = 0

        dmg = int(dmg * (1 - self.player_data["armadura"]))

        self.p_hp -= dmg
        return dmg

    @discord.ui.button(label="⚔️ Atacar", style=discord.ButtonStyle.danger)
    async def atacar(self, interaction: discord.Interaction, button: discord.ui.Button):

        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message("No es tu batalla.", ephemeral=True)

        dmg_base = random.randint(
            self.player_data["ataque"] + self.player_data["arma_primaria"] - 2,
            self.player_data["ataque"] + self.player_data["arma_primaria"] + 2
        )

        crit = random.randint(1, 100) <= self.player_data["critico"]

        if crit:
            dmg_base = int(dmg_base * self.player_data["crit_dmg"])
            self.log = f"💥 CRÍTICO! {dmg_base} daño"
        else:
            self.log = f"Hiciste {dmg_base} daño"

        self.e_hp -= dmg_base

        efecto = random.randint(1, 100)

        if efecto <= 10:
            self.veneno = True
            self.log += "\n☠️ Envenenado!"
        elif efecto <= 18:
            self.quemadura = True
            self.log += "\n🔥 Quemado!"
        elif efecto <= 23:
            self.congelado = True
            self.log += "\n❄️ Congelado!"

        if self.e_hp <= 0:
            self.e_hp = 0
            await self.victoria(interaction)
            return

        dmg_enemy = await self.enemy_turn()

        if self.p_hp <= 0:
            self.p_hp = 0
            self.log += "\n💀 Has sido derrotado"
            await self.update_message(interaction, discord.Color.red(), True)
            return

        self.log += f"\nRecibiste {dmg_enemy} daño"
        await self.update_message(interaction)

    async def victoria(self, interaction):

        datos = cargar_datos()
        user_id = str(interaction.user.id)

        xp = random.randint(20, 40) * self.player_data["nivel"]
        oro = random.randint(30, 60) * self.player_data["nivel"]

        datos[user_id]["xp"] += xp
        datos[user_id]["oro"] += oro
        datos[user_id]["victorias"] += 1

        msg = ""

        while datos[user_id]["xp"] >= xp_necesaria(datos[user_id]["nivel"]):
            datos[user_id]["xp"] -= xp_necesaria(datos[user_id]["nivel"])
            datos[user_id]["nivel"] += 1
            datos[user_id]["ataque"] += 5
            datos[user_id]["hp_max"] += 15
            datos[user_id]["defensa"] += 2

            clase = datos[user_id]["clase"]

            if clase == "guerrero":
                datos[user_id]["defensa"] += 3
            elif clase == "asesino":
                datos[user_id]["critico"] += 2
                datos[user_id]["evasión"] += 2
            elif clase == "paladin":
                datos[user_id]["armadura"] += 0.02

            msg += f"\n🆙 Subiste a nivel {datos[user_id]['nivel']}!"

        guardar_datos(datos)

        self.log = f"🏆 Victoria!\n+{xp} XP\n+{oro} Oro{msg}"

        await self.update_message(interaction, discord.Color.green(), True)

    @discord.ui.button(label="🔄 Cambiar Arma", style=discord.ButtonStyle.secondary)
    async def cambiar_arma(self, interaction: discord.Interaction, button: discord.ui.Button):

        if interaction.user.id != self.owner_id:
            return

        self.player_data["arma_primaria"], self.player_data["arma_secundaria"] = \
            self.player_data["arma_secundaria"], self.player_data["arma_primaria"]

        self.log = "🔄 Cambiaste tu arma."
        await self.update_message(interaction)

# =========================
# COMANDOS
# =========================

@tree.command(name="registrar", description="Crear personaje")
@app_commands.describe(clase="guerrero, asesino o paladin")
async def registrar(interaction: discord.Interaction, clase: str):

    clases = {
        "guerrero": {"hp_max":130,"ataque":12,"defensa":10,"evasión":5,"critico":5,"crit_dmg":1.5,"armadura":0.15},
        "asesino": {"hp_max":90,"ataque":14,"defensa":4,"evasión":20,"critico":20,"crit_dmg":2.0,"armadura":0.05},
        "paladin": {"hp_max":120,"ataque":10,"defensa":12,"evasión":8,"critico":8,"crit_dmg":1.5,"armadura":0.25}
    }

    clase = clase.lower()

    if clase not in clases:
        return await interaction.response.send_message("Clase inválida.", ephemeral=True)

    datos = cargar_datos()
    user_id = str(interaction.user.id)

    if user_id in datos:
        return await interaction.response.send_message("Ya tienes personaje.", ephemeral=True)

    datos[user_id] = {
        "clase": clase,
        "nivel":1,
        "xp":0,
        "victorias":0,
        "oro":100,
        "pociones":0,
        "arma_primaria":0,
        "arma_secundaria":5,
        **clases[clase]
    }

    guardar_datos(datos)

    await interaction.response.send_message(f"🧙 Elegiste {clase.capitalize()}!")

@tree.command(name="stats", description="Ver estadísticas")
async def stats(interaction: discord.Interaction):

    datos = cargar_datos()
    user_id = str(interaction.user.id)

    if user_id not in datos:
        return await interaction.response.send_message("Usa /registrar primero.", ephemeral=True)

    p = datos[user_id]

    embed = discord.Embed(title=f"📊 {interaction.user.name}", color=discord.Color.gold())

    embed.add_field(name="Clase", value=p["clase"])
    embed.add_field(name="Nivel", value=p["nivel"])
    embed.add_field(name="HP", value=p["hp_max"])
    embed.add_field(name="Ataque", value=p["ataque"])
    embed.add_field(name="Defensa", value=p["defensa"])
    embed.add_field(name="Evasión", value=f"{p['evasión']}%")
    embed.add_field(name="Crítico", value=f"{p['critico']}%")
    embed.add_field(name="Armadura", value=f"{int(p['armadura']*100)}%")

    xp_max = xp_necesaria(p["nivel"])
    embed.add_field(
        name="Experiencia",
        value=f"{barra_xp(p['xp'], xp_max)}\n{p['xp']}/{xp_max}",
        inline=False
    )

    await interaction.response.send_message(embed=embed)

@tree.command(name="pelear", description="Iniciar batalla")
async def pelear(interaction: discord.Interaction):

    datos = cargar_datos()
    user_id = str(interaction.user.id)

    if user_id not in datos:
        return await interaction.response.send_message("Usa /registrar primero.", ephemeral=True)

    player = datos[user_id]
    lvl = player["nivel"]

    enemy = {
        "hp": random.randint(80,120) + lvl*20,
        "atk": random.randint(8,15) + lvl*3
    }

    enemy_name = random.choice(["Dragón Menor","Orco Brutal","Hechicero Oscuro","Bestia Salvaje"])

    view = BattleView(interaction, player, enemy, enemy_name)

    embed = discord.Embed(
        title=f"⚔️ ¡{enemy_name} apareció!",
        description="Elige tu acción",
        color=discord.Color.blue()
    )

    embed.add_field(name="Tu HP", value=player["hp_max"])
    embed.add_field(name="HP Enemigo", value=enemy["hp"])

    await interaction.response.send_message(embed=embed, view=view)

@bot.event
async def on_ready():
    await tree.sync()
    print(f"Bot conectado como {bot.user}")

bot.run(TOKEN)
