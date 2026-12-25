"""Тесты модуля геймификации: +15 фокус-звёзд, рост энергии 88% -> 95%, магазин."""

import pytest

from kasumimi.core.gamification import GamificationEngine


def test_reward_break_increments_stars_and_energy() -> None:
    engine = GamificationEngine(stars=30, energy=88)
    stars, energy = engine.reward_break_completed()
    assert stars == 45
    assert energy == 95


def test_shop_purchase_and_equip() -> None:
    engine = GamificationEngine(stars=50, energy=88)
    item = engine.purchase_item("glasses_blueblock")
    assert item.price_stars == 45
    assert engine.stars == 5
    assert "glasses_blueblock" in engine.owned_items

    engine.equip_item("glasses_blueblock")
    assert engine.equipped_item == "glasses_blueblock"

    with pytest.raises(ValueError):
        engine.purchase_item("scarf_peach")
