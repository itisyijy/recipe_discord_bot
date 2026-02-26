"""Discord command for recipe recommendation."""

import asyncio
import logging

import discord
from discord import app_commands
from discord.ext import commands

from app.services.inventory_service import InventoryService
from app.services.recommendation_service import RecommendationService
from app.utils.embeds import build_error_embed, build_recommendation_embed

logger = logging.getLogger(__name__)


class RecommendCog(commands.Cog):
    """Handles Gemini-powered recipe suggestion commands."""

    def __init__(
        self,
        inventory_service: InventoryService,
        recommendation_service: RecommendationService,
    ) -> None:
        self.inventory_service = inventory_service
        self.recommendation_service = recommendation_service

    @commands.command(name="추천")
    async def recommend_recipe(self, ctx: commands.Context, *, extra_request: str = "") -> None:
        """!추천 [추가요청(선택)]"""
        await self._send_recipe_recommendation(send=ctx.send, extra_request=extra_request)

    @app_commands.command(name="추천", description="냉장고 재료 기반으로 가성비 레시피를 추천합니다.")
    @app_commands.describe(request="추가 요청 (예: 내일 점심 메뉴 기준으로 추천)")
    async def recommend_recipe_slash(
        self,
        interaction: discord.Interaction,
        request: str | None = None,
    ) -> None:
        await interaction.response.defer(thinking=True)

        async def _responder(*, embed: discord.Embed) -> None:
            await interaction.followup.send(embed=embed)

        await self._send_recipe_recommendation(send=_responder, extra_request=request or "")

    async def _send_recipe_recommendation(self, send, extra_request: str = "") -> None:
        try:
            items = self.inventory_service.get_inventory()
            recent_meals = self.inventory_service.get_recent_meal_names(limit=10)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to load inventory before recommendation: %s", exc)
            await send(embed=build_error_embed("추천 전에 재료 목록을 불러오지 못했습니다."))
            return

        if not items:
            await send(embed=build_error_embed("등록된 재료가 없습니다. 먼저 `!등록` 명령으로 재료를 추가해 주세요."))
            return

        # Gemini SDK call is synchronous, so run it in a worker thread.
        recommendation = await asyncio.to_thread(
            self.recommendation_service.generate_recipe,
            items,
            recent_meals,
            extra_request,
        )
        await send(embed=build_recommendation_embed(recommendation))

    @commands.command(name="질문")
    async def ask_gemini(self, ctx: commands.Context, *, question: str = "") -> None:
        """!질문 [내용]"""
        if not question.strip():
            await ctx.send(embed=build_error_embed("질문을 입력해 주세요. 예: `!질문 감자로 만들 수 있는 반찬 3개`"))
            return

        try:
            items = self.inventory_service.get_inventory()
            recent_meals = self.inventory_service.get_recent_meal_names(limit=10)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to load context for question: %s", exc)
            await ctx.send(embed=build_error_embed("질문 전 컨텍스트를 불러오지 못했습니다."))
            return

        answer = await asyncio.to_thread(self.recommendation_service.ask_general, question, items, recent_meals)
        await ctx.send(embed=build_recommendation_embed(answer))

    @app_commands.command(name="질문", description="Gemini에게 자유 질문을 보냅니다.")
    @app_commands.describe(question="질문 내용")
    async def ask_gemini_slash(self, interaction: discord.Interaction, question: str) -> None:
        if not question.strip():
            await interaction.response.send_message(
                embed=build_error_embed("질문을 입력해 주세요."),
                ephemeral=True,
            )
            return

        try:
            items = self.inventory_service.get_inventory()
            recent_meals = self.inventory_service.get_recent_meal_names(limit=10)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to load context for slash question: %s", exc)
            await interaction.response.send_message(
                embed=build_error_embed("질문 전 컨텍스트를 불러오지 못했습니다."),
                ephemeral=True,
            )
            return

        await interaction.response.defer(thinking=True)
        answer = await asyncio.to_thread(self.recommendation_service.ask_general, question, items, recent_meals)
        await interaction.followup.send(embed=build_recommendation_embed(answer))


async def setup(bot: commands.Bot) -> None:
    """discord.py extension entrypoint."""
    inventory_service = getattr(bot, "inventory_service", None)
    recommendation_service = getattr(bot, "recommendation_service", None)
    if inventory_service is None or recommendation_service is None:
        raise RuntimeError("Bot is missing inventory/recommendation service dependencies.")
    await bot.add_cog(RecommendCog(inventory_service, recommendation_service))
