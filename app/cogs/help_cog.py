"""Help commands with usage examples."""

import discord
from discord import app_commands
from discord.ext import commands

from app.utils.embeds import build_help_embed


class HelpCog(commands.Cog):
    """Provides help and command examples."""

    @commands.command(name="도움")
    async def help_prefix(self, ctx: commands.Context) -> None:
        """!도움"""
        await ctx.send(embed=build_help_embed())

    @app_commands.command(name="도움", description="명령어 목록과 입력 예시를 보여줍니다.")
    async def help_slash(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_message(embed=build_help_embed(), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(HelpCog())
