"""Application entrypoint for the budget fridge Discord bot."""

from datetime import date
import logging

import discord
from discord import app_commands
from discord.ext import commands

from app.core.config import Config, load_config, validate_config
from app.core.logging import configure_logging
from app.db.schema import initialize_database
from app.repositories.inventory_repository import InventoryRepository
from app.services.inventory_service import InventoryService
from app.services.recommendation_service import RecommendationService
from app.utils.embeds import build_error_embed

logger = logging.getLogger(__name__)


class RestrictedCommandTree(app_commands.CommandTree):
    """Global app-command channel restriction hook."""

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        allowed_channel_id = getattr(self.client, "allowed_channel_id", None)
        if allowed_channel_id is None:
            return True
        channel = interaction.channel
        return channel is not None and channel.id == allowed_channel_id


class FridgeBot(commands.Bot):
    """Discord bot with dependency-injected services for each command cog."""

    def __init__(self, config: Config) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents, help_command=None, tree_cls=RestrictedCommandTree)

        repository = InventoryRepository(config.db_path)
        self.inventory_service = InventoryService(repository)
        self.recommendation_service = RecommendationService(config.gemini_api_key, config.gemini_model)
        self.allowed_channel_id = config.allowed_channel_id
        self.add_check(self._restrict_prefix_channel)

    async def _restrict_prefix_channel(self, ctx: commands.Context) -> bool:
        if self.allowed_channel_id is None:
            return True
        channel = ctx.channel
        return channel is not None and channel.id == self.allowed_channel_id

    async def setup_hook(self) -> None:
        await self.load_extension("app.cogs.inventory_cog")
        await self.load_extension("app.cogs.recommend_cog")
        await self.load_extension("app.cogs.help_cog")
        synced = await self.tree.sync()
        logger.info("Synced %d slash command(s)", len(synced))


def main() -> None:
    """Initialize dependencies and run the bot process."""
    configure_logging()
    config = load_config()

    for warning in validate_config(config):
        logger.warning(warning)

    if not config.discord_token:
        raise RuntimeError("DISCORD_TOKEN is not set. Configure .env or environment variables.")

    initialize_database(config.db_path)
    repository = InventoryRepository(config.db_path)
    deleted_count = repository.delete_expired_items(date.today().isoformat())
    if deleted_count > 0:
        logger.info("Startup cleanup removed %d expired inventory item(s).", deleted_count)
    if config.allowed_channel_id is not None:
        logger.info("Command restriction enabled for channel ID: %d", config.allowed_channel_id)
    bot = FridgeBot(config)

    def _channel_restriction_message(channel_id: int | None) -> str:
        if channel_id is None:
            return "이 채널에서는 명령어를 사용할 수 없습니다."
        return f"이 봇은 지정 채널(<#{channel_id}>)에서만 명령어를 사용할 수 있습니다."

    @bot.event
    async def on_ready() -> None:
        logger.info("Logged in as %s (id=%s)", bot.user, getattr(bot.user, "id", "unknown"))

    @bot.tree.error
    async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        if isinstance(error, app_commands.CheckFailure):
            embed = build_error_embed(_channel_restriction_message(config.allowed_channel_id))
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        logger.exception("Unhandled app command error: %s", error)
        embed = build_error_embed("명령 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.")
        if interaction.response.is_done():
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, ephemeral=True)

    @bot.event
    async def on_command_error(ctx: commands.Context, error: commands.CommandError) -> None:
        if isinstance(error, commands.CheckFailure):
            await ctx.send(embed=build_error_embed(_channel_restriction_message(config.allowed_channel_id)))
            return
        if isinstance(error, commands.CommandNotFound):
            await ctx.send(
                embed=build_error_embed(
                    "알 수 없는 명령어입니다. 사용 가능한 명령어: "
                    "`!등록`, `!냉장고`, `!삭제`, `!사용`, `!사용업로드`, `!식사기록`, `!식사내역`, `!추천`, `!질문`, `!도움`\n"
                    "또는 `/도움`으로 슬래시 명령 안내를 확인할 수 있습니다."
                )
            )
            return
        logger.exception("Unhandled command error: %s", error)
        await ctx.send(embed=build_error_embed("명령 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."))

    bot.run(config.discord_token)


if __name__ == "__main__":
    main()
