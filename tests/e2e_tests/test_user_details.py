from playwright.sync_api import Page

from testkit.factory import new_user
from testkit.models import RunContext
from testkit.scenarios import DASHBOARD_VIEW_USER_DETAILS, \
    DASHBOARD_EDIT_USER_DETAILS, DASHBOARD_EDIT_USER_PASSWORD, DASHBOARD_DELETE_USER


def test_view_user_details(page: Page):
    ctx = RunContext(
        user=new_user(),
    )
    scenario = DASHBOARD_VIEW_USER_DETAILS()
    for step in scenario.steps:
        step(page, ctx)


def test_edit_user_details(page: Page):
    ctx = RunContext(
        user=new_user(),
    )
    scenario = DASHBOARD_EDIT_USER_DETAILS()
    for step in scenario.steps:
        step(page, ctx)


def test_edit_user_password(page: Page):
    ctx = RunContext(
        user=new_user(),
    )
    scenario = DASHBOARD_EDIT_USER_PASSWORD()
    for step in scenario.steps:
        step(page, ctx)


def test_delete_user(page: Page):
    ctx = RunContext(
        user=new_user(),
    )
    scenario = DASHBOARD_DELETE_USER()
    for step in scenario.steps:
        step(page, ctx)