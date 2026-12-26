"""Uses the app in a real browser, like a person would.

pip install playwright && playwright install chromium
"""

import dataclasses
import os
import socket
import threading
import time

import pytest
import uvicorn

from backend.config import Settings
from backend.main import create_app

sync_api = pytest.importorskip("playwright.sync_api")
PHONE = {"width": 375, "height": 760}


@pytest.fixture(scope="module")
def address(catalogue, recommender, tmp_path_factory):
    settings = dataclasses.replace(Settings(), database=tmp_path_factory.mktemp("db") / "web.db")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    config = uvicorn.Config(
        create_app(settings, catalogue, recommender), port=port, log_level="error"
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(5)


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        yield b
        b.close()


@pytest.fixture
def page(browser, address):
    context = browser.new_context(base_url=address, viewport={"width": 1300, "height": 900})
    page = context.new_page()
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.errors = errors
    yield page
    context.close()


def pick(page, text, count):
    box = page.get_by_role("combobox", name="Add a movie you love")
    box.fill(text)
    box.press("Enter")
    sync_api.expect(page.locator(".picks button")).to_have_count(count)


def sign_up(page, name):
    page.goto("/register")
    page.get_by_label("Username").fill(name)
    page.get_by_label("Password").fill("password-123")
    page.get_by_role("button", name="Create account").click()
    page.get_by_role("heading", name="My movies").wait_for()


# ---------- in the browser ----------


def test_pick_movies_and_get_suggestions(page):
    page.goto("/")
    pick(page, "inceptoin", 1)
    pick(page, "the matrix", 2)
    page.get_by_role("heading", name="Watch next").wait_for()
    sync_api.expect(page.locator(".why").first).to_contain_text("Because you like")
    page.get_by_role("button", name="Remove Inception").click()
    sync_api.expect(page.locator(".picks button")).to_have_count(1)
    assert not page.errors


def test_picks_survive_reload_and_back(page):
    page.goto("/?mix=27205,603")
    sync_api.expect(page.locator(".picks button")).to_have_count(2)
    page.reload()
    sync_api.expect(page.locator(".picks button")).to_have_count(2)
    page.locator(".grid .card a").first.click()
    page.wait_for_url("**/movie/*")
    page.go_back()
    sync_api.expect(page.locator(".picks button")).to_have_count(2)


def test_narrowed_suggestions_stay_in_the_link(page):
    page.goto("/?mix=1726")
    page.get_by_label("Genre").select_option("Comedy")
    page.wait_for_url("**genre=Comedy**")
    page.get_by_label("Released").select_option("2000")
    page.wait_for_url("**since=2000**")
    page.reload()
    sync_api.expect(page.get_by_label("Genre")).to_have_value("Comedy")
    sync_api.expect(page.get_by_label("Released")).to_have_value("2000")
    sync_api.expect(page.locator(".grid .card")).to_have_count(24)


def test_copy_link(page):
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.goto("/?mix=1726,862")
    page.get_by_role("button", name="Copy link to this list").click()
    sync_api.expect(page.locator("#toast")).to_have_text("Link copied")
    assert page.evaluate("navigator.clipboard.readText()").endswith("/?mix=1726,862")


def test_surprise_opens_a_movie_with_a_trailer_link(page):
    page.goto("/")
    page.get_by_role("button", name="Surprise me").click()
    page.wait_for_url("**/movie/*")
    link = page.get_by_role("link", name="Find trailer on YouTube").get_attribute("href")
    assert link.startswith("https://www.youtube.com/results?search_query=")


def test_only_five_movies_can_be_picked(page):
    page.goto("/?mix=27205,603,862,1726,19995")
    box = page.get_by_role("combobox", name="Add a movie you love")
    box.fill("titanic")
    box.press("Enter")
    sync_api.expect(page.locator("#toast")).to_contain_text("five movies")
    sync_api.expect(page.locator(".picks button")).to_have_count(5)


def test_search_with_the_keyboard(page):
    page.goto("/")
    box = page.get_by_role("combobox", name="Search movies and people")
    box.fill("tarantino")
    page.get_by_role("option", name="Quentin Tarantino").wait_for()
    box.press("ArrowDown")
    box.press("Enter")
    page.get_by_role("heading", name="Quentin Tarantino").wait_for()


def test_search_without_a_match_says_so(page):
    page.goto("/")
    page.get_by_role("combobox", name="Search movies and people").fill("zzzzqqqq")
    page.get_by_text('No movie found for "zzzzqqqq"').wait_for()


def test_search_text_is_never_run_as_code(page):
    page.goto("/browse?q=<img src=x onerror=alert(1)>")
    page.get_by_role("heading", name="<img src=x").wait_for()
    assert page.locator("main img").count() == 0


def test_filters_change_the_list_and_can_be_cleared(page):
    page.goto("/browse")
    page.get_by_label("Genre").select_option("Western")
    page.wait_for_url("**genre=Western**")
    sync_api.expect(page.locator("p.facts")).to_have_text("80 movies")
    page.get_by_label("Rating").select_option("8")
    page.get_by_label("Years").select_option("1930")
    page.get_by_role("link", name="Clear filters").click()
    sync_api.expect(page.locator("p.facts")).to_have_text("4,803 movies")


def test_pages_forward_and_back(page):
    page.goto("/browse")
    page.get_by_role("link", name="Next").click()
    page.get_by_text("Page 2 of 201").wait_for()
    page.get_by_role("link", name="Previous").click()
    page.get_by_text("Page 1 of 201").wait_for()


def test_saving_asks_for_login_then_returns(page):
    page.goto("/movie/1726")
    page.get_by_role("button", name="Add to watchlist").click()
    page.get_by_role("link", name="Create account").click()
    page.get_by_role("heading", name="Create account").wait_for()
    page.get_by_label("Username").fill("returning")
    page.get_by_label("Password").fill("password-123")
    page.get_by_role("button", name="Create account").click()
    page.wait_for_url("**/movie/1726")


def test_watchlist_rating_and_personal_suggestions(page):
    sign_up(page, "watcher")
    page.goto("/movie/1726")
    page.get_by_role("button", name="Add to watchlist").click()
    page.get_by_role("button", name="Remove from watchlist").wait_for()
    page.get_by_role("button", name="5 of 5 stars").click()
    sync_api.expect(page.locator(".stars .on")).to_have_count(5)
    page.get_by_role("link", name="My movies").click()
    page.get_by_text("Because you like Iron Man").first.wait_for()
    sync_api.expect(page.locator(".given")).to_have_text("★★★★★")


def test_wrong_password_shows_a_message(page):
    page.goto("/login")
    page.get_by_label("Username").fill("nobody")
    page.get_by_label("Password").fill("wrong-password")
    page.get_by_role("button", name="Log in").click()
    page.get_by_text("The username or password is wrong.").wait_for()


def test_log_out(page):
    sign_up(page, "leaver")
    page.get_by_role("button", name="Log out").click()
    page.get_by_role("navigation", name="Main").get_by_role("link", name="Log in").wait_for()


def test_delete_account_needs_a_tick(page):
    sign_up(page, "deleter")
    page.get_by_text("Delete account").first.click()
    page.get_by_role("button", name="Delete account").click()
    assert page.url.endswith("/me")
    page.get_by_label("Yes, delete everything").check()
    page.get_by_role("button", name="Delete account").click()
    page.get_by_role("heading", name="What did you love watching?").wait_for()


def test_login_never_sends_people_to_another_website(page):
    page.goto("/login?next=//evil.example")
    page.get_by_role("link", name="Create account").click()
    page.get_by_role("heading", name="Create account").wait_for()
    assert "evil" not in page.url


@pytest.mark.parametrize("path", ["/movie/999999999", "/no-such-page"])
def test_wrong_address_shows_a_way_home(page, path):
    page.goto(path)
    page.get_by_role("link", name="Go to the home page").click()
    page.get_by_role("heading", name="What did you love watching?").wait_for()


@pytest.mark.parametrize("path", ["/", "/?mix=27205,603", "/browse", "/movie/1726", "/register"])
def test_pages_fit_a_phone(page, path):
    page.set_viewport_size(PHONE)
    page.goto(path)
    page.locator("main h1").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]


def test_server_stopped_shows_a_clear_message(page):
    page.goto("/")
    page.locator(".hero").wait_for()
    page.route("**/api/**", lambda route: route.abort())
    page.get_by_role("link", name="Browse").click()
    page.get_by_text("Can't reach the app").wait_for()
    page.unroute("**/api/**")
    page.get_by_role("button", name="Try again").click()
    page.get_by_role("heading", name="All movies").wait_for()
