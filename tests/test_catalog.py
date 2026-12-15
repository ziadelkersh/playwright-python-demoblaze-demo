"""Browsing the store."""
import pytest

from framework.pages.home_page import HomePage


@pytest.mark.catalog
def test_home_lists_products(home_page: HomePage) -> None:
    names = home_page.product_names()

    assert len(names) >= 9, f"expected at least 9 products, found {len(names)}: {names}"
    assert "Samsung galaxy s6" in names


@pytest.mark.catalog
def test_laptops_category_filters_the_list(home_page: HomePage) -> None:
    home_page.filter_by_laptops()

    names = home_page.product_names()

    assert names, "the laptops category returned nothing"
    assert any("MacBook" in name for name in names), f"no laptop in {names}"
    assert not any("Nokia" in name for name in names), f"phones leaked into the laptop list: {names}"
