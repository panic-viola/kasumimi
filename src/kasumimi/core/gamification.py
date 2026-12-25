"""Движок геймификации: фокус-звёзды, энергия маскота, серия дней, гардероб и магазин."""

from __future__ import annotations

from dataclasses import dataclass

STARS_PER_BREAK = 15
ENERGY_GAIN_PER_BREAK = 7
BASE_ENERGY = 88
MAX_ENERGY = 100
MIN_ENERGY = 10


@dataclass(frozen=True)
class ShopItem:
    item_id: str
    title: str
    category: str
    price_stars: int
    description: str


DEFAULT_CATALOG: tuple[ShopItem, ...] = (
    ShopItem(
        item_id="glasses_blueblock",
        title="Очки Blue-Blocker",
        category="Аксессуар",
        price_stars=45,
        description="Стильная оправа с фильтром синего спектра для маскота.",
    ),
    ShopItem(
        item_id="scarf_peach",
        title="Шарф Peach Fuzz",
        category="Одежда",
        price_stars=60,
        description="Тёплый персиковый шарф в цветах дизайн-системы Kasumimi.",
    ),
    ShopItem(
        item_id="headphones_lofi",
        title="Наушники Lo-Fi Studio",
        category="Аксессуар",
        price_stars=90,
        description="Уютные накладные наушники для режима глубокого фокуса.",
    ),
    ShopItem(
        item_id="plant_bonsai",
        title="Мини-бонсай на стол",
        category="Комната",
        price_stars=120,
        description="Декор для комнаты маскота, символизирующий спокойный ритм.",
    ),
)


class GamificationEngine:
    """Управление наградами, энергией маскота и покупками за фокус-звёзды."""

    def __init__(
        self,
        stars: int = 30,
        energy: int = BASE_ENERGY,
        streak_days: int = 1,
        owned_items: set[str] | None = None,
        equipped_item: str | None = None,
    ) -> None:
        self.stars = max(0, stars)
        self.energy = max(MIN_ENERGY, min(MAX_ENERGY, energy))
        self.streak_days = max(0, streak_days)
        self.owned_items: set[str] = set(owned_items or set())
        self.equipped_item: str | None = equipped_item

    def reward_break_completed(self) -> tuple[int, int]:
        """Начисление +15 фокус-звёзд и +7% энергии (например, 88% -> 95%)."""
        self.stars += STARS_PER_BREAK
        self.energy = min(MAX_ENERGY, self.energy + ENERGY_GAIN_PER_BREAK)
        return self.stars, self.energy

    def penalize_snooze(self) -> int:
        """Мягкое снижение энергии маскота при пропуске перерыва."""
        self.energy = max(MIN_ENERGY, self.energy - 3)
        return self.energy

    def increment_streak(self) -> int:
        self.streak_days += 1
        return self.streak_days

    def purchase_item(self, item_id: str) -> ShopItem:
        catalog_map = {item.item_id: item for item in DEFAULT_CATALOG}
        if item_id not in catalog_map:
            raise KeyError(f"Предмет не найден в каталоге: {item_id}")
        item = catalog_map[item_id]
        if item_id in self.owned_items:
            raise ValueError(f"Предмет уже куплен: {item.title}")
        if self.stars < item.price_stars:
            raise ValueError(
                f"Недостаточно фокус-звёзд: требуется {item.price_stars}, доступно {self.stars}"
            )
        self.stars -= item.price_stars
        self.owned_items.add(item_id)
        return item

    def equip_item(self, item_id: str) -> None:
        if item_id not in self.owned_items:
            raise ValueError("Нельзя надеть некупленный предмет")
        self.equipped_item = item_id
