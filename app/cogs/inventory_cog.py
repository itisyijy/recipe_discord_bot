"""Discord commands for inventory management."""

import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from app.services.inventory_service import InventoryService, UsageUploadSummary
from app.utils.embeds import build_error_embed, build_inventory_embed, build_meal_history_embed, build_success_embed
from app.utils.parsers import MEAL_LOG_USAGE, REGISTER_USAGE, USAGE_USAGE

logger = logging.getLogger(__name__)


class InventoryCog(commands.Cog):
    """Handles ingredient registration, fridge listing, and usage tracking commands."""

    def __init__(self, inventory_service: InventoryService) -> None:
        self.inventory_service = inventory_service

    def _build_register_success_message(self, created) -> str:
        return (
            f"재료명: {created.item_name}\n"
            f"수량: {created.amount}\n"
            f"가격: {created.price:,}원\n"
            f"구매일: {created.date}\n"
            f"유통기한: {created.expiry_date or '미입력'}"
        )

    def _build_usage_success_message(self, result) -> str:
        memo_text = result.memo or "-"
        return (
            f"재료명: {result.item_name}\n"
            f"사용량: {result.used_raw}\n"
            f"기록일: {result.used_date}\n"
            f"메모: {memo_text}\n"
            f"남은 수량(추정): {self.inventory_service.format_quantity(result.remaining_after)}{result.used_unit}"
        )

    def _build_upload_summary_message(self, summary: UsageUploadSummary) -> str:
        description = (
            f"성공: {summary.success_count}건\n"
            f"실패: {summary.failure_count}건\n"
            "오류는 최대 10건까지 표시됩니다."
        )
        if summary.errors:
            description += "\n\n" + "\n".join(f"- {message}" for message in summary.errors)
        return description

    def _build_delete_success_message(self, deleted) -> str:
        return (
            f"삭제 ID: {deleted.id}\n"
            f"재료명: {deleted.item_name}\n"
            f"수량: {deleted.amount}\n"
            f"구매가: {deleted.price:,}원\n"
            f"구매일: {deleted.date}"
        )

    def _build_meal_log_success_message(self, record) -> str:
        memo_text = record.memo or "-"
        return (
            f"메뉴: {record.menu_name}\n"
            f"날짜: {record.eaten_date}\n"
            f"메모: {memo_text}"
        )

    @commands.command(name="등록")
    async def register_item(self, ctx: commands.Context, *, raw: str = "") -> None:
        """!등록 [재료명] [가격] [수량] [유통기한(선택)]"""
        if not raw.strip():
            await ctx.send(embed=build_error_embed(f"입력값이 없습니다.\n{REGISTER_USAGE}"))
            return

        try:
            created = self.inventory_service.register_item_from_raw(raw)
        except ValueError as exc:
            await ctx.send(embed=build_error_embed(str(exc)))
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to register inventory item: %s", exc)
            await ctx.send(embed=build_error_embed("재료 등록 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."))
            return

        await ctx.send(embed=build_success_embed("재료 등록 완료", self._build_register_success_message(created)))

    @app_commands.command(name="등록", description="재료를 가격/수량/유통기한과 함께 등록합니다.")
    @app_commands.describe(
        item_name="재료명 (예: 대패삼겹살)",
        price="가격 (예: 9000원)",
        amount="수량 (예: 1kg, 3개)",
        expiry_date="유통기한 YYYY-MM-DD (선택)",
    )
    async def register_item_slash(
        self,
        interaction: discord.Interaction,
        item_name: str,
        price: str,
        amount: str,
        expiry_date: Optional[str] = None,
    ) -> None:
        try:
            created = self.inventory_service.register_item(
                item_name=item_name,
                price_raw=price,
                amount=amount,
                expiry_date_raw=expiry_date,
            )
        except ValueError as exc:
            await interaction.response.send_message(embed=build_error_embed(str(exc)), ephemeral=True)
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to register inventory item via slash: %s", exc)
            await interaction.response.send_message(
                embed=build_error_embed("재료 등록 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."),
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            embed=build_success_embed("재료 등록 완료", self._build_register_success_message(created))
        )

    @commands.command(name="냉장고")
    async def show_inventory(self, ctx: commands.Context) -> None:
        """!냉장고"""
        try:
            items = self.inventory_service.get_inventory()
            remaining_map = self.inventory_service.get_remaining_by_item()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to fetch inventory list: %s", exc)
            await ctx.send(embed=build_error_embed("냉장고 목록을 불러오지 못했습니다."))
            return

        await ctx.send(embed=build_inventory_embed(items, remaining_map=remaining_map))

    @app_commands.command(name="냉장고", description="현재 등록된 냉장고 재료와 추정 잔량을 보여줍니다.")
    async def show_inventory_slash(self, interaction: discord.Interaction) -> None:
        try:
            items = self.inventory_service.get_inventory()
            remaining_map = self.inventory_service.get_remaining_by_item()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to fetch inventory list via slash: %s", exc)
            await interaction.response.send_message(embed=build_error_embed("냉장고 목록을 불러오지 못했습니다."), ephemeral=True)
            return

        await interaction.response.send_message(embed=build_inventory_embed(items, remaining_map=remaining_map))

    @commands.command(name="삭제")
    async def delete_item(self, ctx: commands.Context, item_id: str = "") -> None:
        """!삭제 [ID]"""
        if not item_id.strip():
            await ctx.send(embed=build_error_embed("삭제할 ID를 입력해 주세요. 예: `!삭제 3`"))
            return

        try:
            target_id = int(item_id)
            deleted = self.inventory_service.delete_item(target_id)
        except ValueError as exc:
            await ctx.send(embed=build_error_embed(str(exc)))
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to delete inventory item: %s", exc)
            await ctx.send(embed=build_error_embed("재료 삭제 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."))
            return

        await ctx.send(embed=build_success_embed("재료 삭제 완료", self._build_delete_success_message(deleted)))

    @app_commands.command(name="삭제", description="ID로 재료 항목 1건을 삭제합니다.")
    @app_commands.describe(item_id="삭제할 항목 ID (`/냉장고` 또는 `!냉장고`에서 확인)")
    async def delete_item_slash(self, interaction: discord.Interaction, item_id: int) -> None:
        try:
            deleted = self.inventory_service.delete_item(item_id)
        except ValueError as exc:
            await interaction.response.send_message(embed=build_error_embed(str(exc)), ephemeral=True)
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to delete inventory item via slash: %s", exc)
            await interaction.response.send_message(
                embed=build_error_embed("재료 삭제 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."),
                ephemeral=True,
            )
            return

        await interaction.response.send_message(embed=build_success_embed("재료 삭제 완료", self._build_delete_success_message(deleted)))

    @commands.command(name="사용")
    async def use_item(self, ctx: commands.Context, *, raw: str = "") -> None:
        """!사용 [재료명] [사용량] [메모(선택)]"""
        if not raw.strip():
            await ctx.send(embed=build_error_embed(f"입력값이 없습니다.\n{USAGE_USAGE}"))
            return

        try:
            result = self.inventory_service.use_item_from_raw(raw)
        except ValueError as exc:
            await ctx.send(embed=build_error_embed(str(exc)))
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to register item usage: %s", exc)
            await ctx.send(embed=build_error_embed("사용량 기록 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."))
            return

        await ctx.send(embed=build_success_embed("사용량 기록 완료", self._build_usage_success_message(result)))

    @app_commands.command(name="사용", description="재료 사용량을 기록합니다.")
    @app_commands.describe(
        item_name="재료명 (예: 대패삼겹살)",
        used_amount="사용량 (예: 0.2kg, 1개)",
        memo="메모 (선택)",
    )
    async def use_item_slash(
        self,
        interaction: discord.Interaction,
        item_name: str,
        used_amount: str,
        memo: Optional[str] = None,
    ) -> None:
        try:
            result = self.inventory_service.use_item(item_name=item_name, used_raw=used_amount, memo=memo)
        except ValueError as exc:
            await interaction.response.send_message(embed=build_error_embed(str(exc)), ephemeral=True)
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to register usage via slash: %s", exc)
            await interaction.response.send_message(
                embed=build_error_embed("사용량 기록 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."),
                ephemeral=True,
            )
            return

        await interaction.response.send_message(embed=build_success_embed("사용량 기록 완료", self._build_usage_success_message(result)))

    @commands.command(name="사용업로드")
    async def upload_usage_csv(self, ctx: commands.Context) -> None:
        """
        Upload usage history in CSV format.

        Required columns: item_name, used_amount
        Optional columns: used_date, memo
        """
        attachment: Optional[discord.Attachment] = ctx.message.attachments[0] if ctx.message.attachments else None
        if attachment is None:
            await ctx.send(
                embed=build_error_embed(
                    "CSV 파일을 첨부해 주세요.\n필수 헤더: item_name, used_amount\n선택 헤더: used_date, memo"
                )
            )
            return

        await self._handle_upload_attachment(attachment=attachment, respond=ctx.send)

    @app_commands.command(name="사용업로드", description="CSV 첨부 파일로 사용량을 일괄 등록합니다.")
    @app_commands.describe(file="CSV 파일 첨부 (필수 헤더: item_name, used_amount)")
    async def upload_usage_csv_slash(self, interaction: discord.Interaction, file: discord.Attachment) -> None:
        async def _responder(*, embed: discord.Embed) -> None:
            await interaction.response.send_message(embed=embed, ephemeral=True)

        await self._handle_upload_attachment(attachment=file, respond=_responder)

    @commands.command(name="식사기록")
    async def log_meal(self, ctx: commands.Context, *, raw: str = "") -> None:
        """!식사기록 [메뉴명] [날짜(선택)]"""
        if not raw.strip():
            await ctx.send(embed=build_error_embed(f"입력값이 없습니다.\n{MEAL_LOG_USAGE}"))
            return

        try:
            record = self.inventory_service.log_meal_from_raw(raw)
        except ValueError as exc:
            await ctx.send(embed=build_error_embed(str(exc)))
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to log meal: %s", exc)
            await ctx.send(embed=build_error_embed("식사 기록 중 오류가 발생했습니다."))
            return

        await ctx.send(embed=build_success_embed("식사 기록 완료", self._build_meal_log_success_message(record)))

    @app_commands.command(name="식사기록", description="먹은 메뉴를 기록합니다.")
    @app_commands.describe(
        menu_name="메뉴명 (예: 김치찌개)",
        eaten_date="식사 날짜 YYYY-MM-DD (선택)",
        memo="메모 (선택)",
    )
    async def log_meal_slash(
        self,
        interaction: discord.Interaction,
        menu_name: str,
        eaten_date: Optional[str] = None,
        memo: Optional[str] = None,
    ) -> None:
        try:
            record = self.inventory_service.log_meal(menu_name=menu_name, eaten_date_raw=eaten_date, memo=memo)
        except ValueError as exc:
            await interaction.response.send_message(embed=build_error_embed(str(exc)), ephemeral=True)
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to log meal via slash: %s", exc)
            await interaction.response.send_message(embed=build_error_embed("식사 기록 중 오류가 발생했습니다."), ephemeral=True)
            return

        await interaction.response.send_message(embed=build_success_embed("식사 기록 완료", self._build_meal_log_success_message(record)))

    @commands.command(name="식사내역")
    async def list_meals(self, ctx: commands.Context, limit: str = "10") -> None:
        """!식사내역 [개수(선택)]"""
        try:
            parsed_limit = int(limit)
        except ValueError:
            await ctx.send(embed=build_error_embed("개수는 숫자로 입력해 주세요. 예: `!식사내역 10`"))
            return

        try:
            records = self.inventory_service.get_recent_meals(limit=parsed_limit)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to list meal history: %s", exc)
            await ctx.send(embed=build_error_embed("식사 내역을 불러오지 못했습니다."))
            return

        await ctx.send(embed=build_meal_history_embed(records))

    @app_commands.command(name="식사내역", description="최근 식사 기록을 조회합니다.")
    @app_commands.describe(limit="조회 개수(1~30, 기본 10)")
    async def list_meals_slash(self, interaction: discord.Interaction, limit: Optional[int] = 10) -> None:
        try:
            records = self.inventory_service.get_recent_meals(limit=limit or 10)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to list meal history via slash: %s", exc)
            await interaction.response.send_message(embed=build_error_embed("식사 내역을 불러오지 못했습니다."), ephemeral=True)
            return

        await interaction.response.send_message(embed=build_meal_history_embed(records), ephemeral=True)

    async def _handle_upload_attachment(self, attachment: discord.Attachment, respond) -> None:
        filename = getattr(attachment, "filename", "")
        if not str(filename).lower().endswith(".csv"):
            await respond(embed=build_error_embed("CSV 파일(.csv)만 업로드할 수 있습니다."))
            return

        try:
            file_bytes = await attachment.read()
            text = file_bytes.decode("utf-8-sig")
            summary = self.inventory_service.import_usage_csv(text)
        except ValueError as exc:
            await respond(embed=build_error_embed(str(exc)))
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to import usage csv: %s", exc)
            await respond(embed=build_error_embed("CSV 업로드 처리 중 오류가 발생했습니다."))
            return

        await respond(embed=build_success_embed("사용량 업로드 결과", self._build_upload_summary_message(summary)))


async def setup(bot: commands.Bot) -> None:
    """discord.py extension entrypoint."""
    inventory_service = getattr(bot, "inventory_service", None)
    if inventory_service is None:
        raise RuntimeError("Bot is missing inventory_service dependency.")
    await bot.add_cog(InventoryCog(inventory_service))
