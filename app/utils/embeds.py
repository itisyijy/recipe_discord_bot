"""Embed builder helpers for consistent Discord responses."""

import discord

from app.models.inventory import InventoryItem
from app.models.meal import MealRecord


def build_success_embed(title: str, description: str) -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=discord.Color.green())
    return embed


def build_error_embed(description: str, title: str = "오류") -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=discord.Color.red())
    return embed


def build_inventory_embed(items: list[InventoryItem], remaining_map: dict[str, str] | None = None) -> discord.Embed:
    if not items:
        return discord.Embed(
            title="내 냉장고",
            description="등록된 재료가 없습니다. `!등록` 명령으로 재료를 추가해 주세요.",
            color=discord.Color.orange(),
        )

    embed = discord.Embed(title="내 냉장고", color=discord.Color.blue())
    remaining_map = remaining_map or {}
    display_items = items[:25]  # Discord embed field limit
    for item in display_items:
        expiry_text = item.expiry_date or "미입력"
        remaining_text = remaining_map.get(item.item_name, "계산불가")
        embed.add_field(
            name=f"{item.item_name} (ID: {item.id})",
            value=(
                f"수량: {item.amount}\n"
                f"추정 잔량: {remaining_text}\n"
                f"구매가: {item.price:,}원\n"
                f"구매일: {item.date}\n"
                f"유통기한: {expiry_text}"
            ),
            inline=False,
        )

    if len(items) > 25:
        embed.set_footer(text=f"총 {len(items)}개 중 최신 25개만 표시했습니다.")
    else:
        embed.set_footer(text=f"총 {len(items)}개 재료")
    return embed


def build_recommendation_embed(content: str) -> discord.Embed:
    trimmed = content.strip()
    if len(trimmed) > 3900:
        trimmed = trimmed[:3900].rstrip() + "\n...(생략)"

    return discord.Embed(
        title="오늘의 가성비 레시피 추천",
        description=trimmed,
        color=discord.Color.purple(),
    )


def build_meal_history_embed(records: list[MealRecord]) -> discord.Embed:
    """Render recent eaten menu history."""
    if not records:
        return discord.Embed(
            title="식사 내역",
            description="기록된 식사 내역이 없습니다. `!식사기록`으로 추가해 주세요.",
            color=discord.Color.orange(),
        )

    embed = discord.Embed(title="최근 식사 내역", color=discord.Color.gold())
    for record in records[:25]:
        memo_text = record.memo or "-"
        embed.add_field(
            name=f"{record.menu_name} (ID: {record.id})",
            value=f"날짜: {record.eaten_date}\n메모: {memo_text}",
            inline=False,
        )
    embed.set_footer(text=f"총 {len(records)}개 (최대 25개 표시)")
    return embed


def build_help_embed() -> discord.Embed:
    """Show command list and input examples for both prefix/slash modes."""
    embed = discord.Embed(
        title="가성비 냉장고 봇 도움말",
        description="`!명령어`와 `/명령어`를 모두 사용할 수 있습니다.",
        color=discord.Color.teal(),
    )
    embed.add_field(
        name="등록",
        value=(
            "`!등록 대패삼겹살 9000원 1kg 2026-03-05`\n"
            "`/등록 재료명:대패삼겹살 가격:9000원 수량:1kg 유통기한:2026-03-05`"
        ),
        inline=False,
    )
    embed.add_field(
        name="냉장고",
        value="`!냉장고`\n`/냉장고`",
        inline=False,
    )
    embed.add_field(
        name="삭제",
        value=(
            "`!삭제 3`\n"
            "`/삭제 item_id:3`\n"
            "ID는 `!냉장고`/`/냉장고`에서 확인"
        ),
        inline=False,
    )
    embed.add_field(
        name="사용",
        value=(
            "`!사용 대패삼겹살 0.2kg 저녁요리`\n"
            "`/사용 재료명:대패삼겹살 사용량:0.2kg 메모:저녁요리`"
        ),
        inline=False,
    )
    embed.add_field(
        name="사용업로드",
        value=(
            "`!사용업로드` + CSV 첨부\n"
            "`/사용업로드 파일:usage.csv`\n"
            "CSV 필수 헤더: `item_name,used_amount`"
        ),
        inline=False,
    )
    embed.add_field(
        name="식사기록/식사내역",
        value=(
            "`!식사기록 김치찌개 2026-02-26` / `/식사기록 메뉴명:김치찌개`\n"
            "`!식사내역` / `/식사내역 limit:10`"
        ),
        inline=False,
    )
    embed.add_field(
        name="추천/질문",
        value=(
            "`!추천 내일 점심으로 가볍게` / `/추천 request:내일 점심으로 가볍게`\n"
            "`!질문 감자 반찬 3개 추천해줘` / `/질문 내용:감자 반찬 3개 추천해줘`\n"
            "(질문에도 냉장고/최근 식사 컨텍스트 자동 포함)"
        ),
        inline=False,
    )
    return embed
