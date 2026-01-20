import random
import re
import time

import requests
from playwright.sync_api import Page, FilePayload

from testkit.config import FRONTEND_URL, BACKEND_URL, ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY, ACCESS_EXP_KEY, \
    REFRESH_EXP_KEY, TOKEN_TYPE_KEY, ROLE_KEY, TEST_PDF_PATH, DOCUMENT_STATUSES, PAYMENT_STATUSES, LANGUAGE_KEY, \
    LICENSE_MAP
from testkit.models import UserContext, BallotPeriodContext, ApplicationContext, PaymentContext
from testkit.utils import decode_jwt, headers, read_file


############################################################################
# Authentication functions
############################################################################


def ui_register(page, user: UserContext) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#registerLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/register")

    page.locator("#firstName").fill(user.firstname)
    page.locator("#lastName").fill(user.lastname)
    page.locator("#email").fill(user.email)
    page.locator("#password").fill(user.password)
    page.locator("#confirmPassword").fill(user.password)

    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(r"/register$", res.url)
    ) as res_info:
        page.locator("#registerButton").click()

    r = res_info.value
    assert r.status == 200, f"Registration failed: {r.status} {r.text()}"

    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    user_id = data.get("user_id") or data.get("id") or data.get("userId")
    assert user_id, f"Registration returned no user id: {r.status} {r.text()}"
    user.id = user_id

    page.wait_for_url(f"{FRONTEND_URL}/login")


def ui_login(page, user: UserContext) -> None:
    if not page.url == f"{FRONTEND_URL}/login":
        page.goto(f"{FRONTEND_URL}/")
        page.locator("#signInLink").click()
        page.wait_for_url(f"{FRONTEND_URL}/login")

    page.locator("#email").fill(user.email)
    page.locator("#password").fill(user.password)

    page.locator("#keepMeLoggedIn").set_checked(random.choice([True, False]))

    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(r"/login$", res.url)
    ) as res_info:
        page.locator("#loginButton").click()

    r = res_info.value
    assert r.status == 200, f"Login failed: {r.status} {r.text()}"

    data = r.json()
    assert "access_token" in data, f"Login returned no access token: {r.status} {r.text()}"

    user.access_token = data.get("access_token")
    user.refresh_token = data.get("refresh_token")
    user.expires_in = int(data.get("expires_in")) if data.get("expires_in") is not None else None
    user.refresh_expires_in = int(data.get("refresh_expires_in")) if data.get(
        "refresh_expires_in") is not None else None
    user.token_type = data.get("token_type")
    user.is_admin = bool(data.get("is_admin"))

    if not user.is_admin:
        assert user.id == decode_jwt(user.access_token)[
            "sub"], f"Login returned invalid user id: {r.status} {r.text()}"

    _verify_local_storage_after_login(page, data)

    page.wait_for_url(f"{FRONTEND_URL}/")


def ui_login_to_register(page) -> None:
    if not page.url == f"{FRONTEND_URL}/login":
        page.goto(f"{FRONTEND_URL}/")
        page.locator("#signInLink").click()
        page.wait_for_url(f"{FRONTEND_URL}/login")

    page.locator("#createAccountLink").click()

    page.wait_for_url(f"{FRONTEND_URL}/register")


def ui_request_reset_password(page, user_email: str) -> None:
    if not page.url == f"{FRONTEND_URL}/login":
        page.locator("#signInLink").click()
        page.wait_for_url("/login")

    page.locator("#forgotPasswortLink").click()

    page.wait_for_url("/forgot-password")
    page.locator("#email").fill(user_email)

    page.locator("#resetPasswordBtn").wait_for(state="visible")
    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(r"/reset-password$", res.url)
    ) as res_info:
        page.locator("#resetPasswordBtn").click()
    r = res_info.value
    assert r.status == 200, f"Password reset request failed: {r.status} {r.text()}"

    page.locator("#returnLinkRequestSent").wait_for(state="visible")
    page.locator("#returnLinkRequestSent").click()
    page.wait_for_url("/login")


def ui_logout(page, user_or_admin: UserContext) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#signOutBtn").click()

    user_or_admin.access_token = ""
    user_or_admin.refresh_token = ""
    user_or_admin.expires_in = 0
    user_or_admin.refresh_expires_in = 0
    user_or_admin.token_type = ""
    user_or_admin.is_admin = False

    page.wait_for_url("/login")


############################################################################
# User functions
############################################################################


def ui_view_user_details(page: Page) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#profileLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/profile")

    page.locator("#homeLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/")


def ui_edit_user_details(page: Page, user: UserContext) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#profileLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/profile")

    page.locator("#firstNameInput").fill(user.firstname)
    page.locator("#lastNameInput").fill(user.lastname)
    page.locator("#emailInput").fill(user.email)
    page.locator("#saveProfileBtn").click()

    page.locator("#saveProfileBtn").wait_for(state="visible")

    page.locator("#homeLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/")


def ui_edit_user_password(page: Page, user: UserContext) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#profileLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/profile")

    page.locator("#currentPasswordInput").fill(user.password)
    page.locator("#newPasswordInput").fill(user.password)
    page.locator("#confirmPasswordInput").fill(user.password)
    page.locator("#changePasswordBtn").click()

    page.locator("#changePasswordBtn").wait_for(state="visible")

    page.locator("#homeLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/")


def ui_delete_user(page: Page) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#profileLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/profile")

    page.locator("#changePasswordBtn").wait_for(state="visible")
    page.locator("#deleteAccBtn").click()

    page.wait_for_url(f"{FRONTEND_URL}/deleteProfile")
    page.locator("#confirmDeleteProfileBtn").click()


############################################################################
# Application functions
############################################################################

def ui_create_application_draft(page: Page, application: ApplicationContext, user: UserContext) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#createNewApplicationBtn").click()
    page.wait_for_url(f"{FRONTEND_URL}/license-application-request")

    page.locator("#cadastral_number").fill(application.cadastral_reference)
    page.locator(f'#rental_license_type_{application.license_type}').check()
    page.locator("#additional_comments").fill(application.remarks)
    page.locator("#consent_legal_data").check()
    page.locator("#consent_personal_data").check()

    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(r"/applications$", res.url)
    ) as res_info:
        page.locator("#saveDraftBtn").click()
    r = res_info.value

    assert r.status == 201, f"Application request failed: {r.status} {r.text()}"
    assert user.id == r.json().get("user_id"), f"Application request returned invalid user id: {r.status} {r.text()}"
    application.id = r.json().get("id")
    application.applied_at = r.json().get("applied_at")
    application.changed_at = r.json().get("changed_at")

    page.wait_for_url(f"{FRONTEND_URL}/")


def ui_create_application(page: Page, application: ApplicationContext, user: UserContext) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#createNewApplicationBtn").click()
    page.wait_for_url(f"{FRONTEND_URL}/license-application-request")

    page.locator("#cadastral_number").fill(application.cadastral_reference)
    page.locator(f'#rental_license_type_{application.license_type}').check()
    page.locator("#additional_comments").fill(application.remarks)
    page.locator("#consent_legal_data").check()
    page.locator("#consent_personal_data").check()

    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(r"/applications$", res.url)
    ) as res_info:
        page.locator("#submitApplicationBtn").click()
    r = res_info.value

    assert r.status == 201, f"Application request failed: {r.status} {r.text()}"
    assert user.id == r.json().get("user_id"), f"Application request returned invalid user id: {r.status} {r.text()}"
    application.id = r.json().get("id")
    application.applied_at = r.json().get("applied_at")
    application.changed_at = r.json().get("changed_at")

    page.wait_for_url(f"{FRONTEND_URL}/license-document-upload/{application.id}")


def ui_edit_application(page: Page, application: ApplicationContext, user: UserContext) -> None:
    if not page.url == f"/license-application-request/edit/{application.id}":
        page.goto(f"/license-application-request/edit/{application.id}")
    page.locator("#cadastral_number").fill(application.cadastral_reference)
    page.locator(f'#rental_license_type_{application.license_type}').check()
    page.locator("#additional_comments").fill(application.remarks)
    page.locator("#consent_legal_data").check()
    page.locator("#consent_personal_data").check()

    with page.expect_response(
            lambda res: res.request.method == "PATCH" and re.search(rf"/applications/{application.id}$", res.url)
    ) as res_info:
        page.locator("#submitApplicationBtn").click()
    r = res_info.value

    assert r.status == 200, f"Application request failed: {r.status} {r.text()}"
    assert user.id == r.json().get("user_id"), f"Application request returned invalid user id: {r.status} {r.text()}"
    application.id = r.json().get("id")
    application.applied_at = r.json().get("applied_at")
    application.changed_at = r.json().get("changed_at")

    page.wait_for_url(f"{FRONTEND_URL}/license-document-upload/{application.id}")


def ui_view_application_details(page: Page, application_id: str):
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    if page.locator("#next-page-button").is_enabled():
        page.locator("#next-page-button").click()

    page.locator(f"#viewDetailsBtn-{application_id}").click()

    page.locator("#closeButton").wait_for(state="visible")
    page.locator(f"#closeButton").click()

    page.locator(f"#viewDetailsBtn-{application_id}").wait_for(state="visible")
    if page.locator("#previous-page-button").is_enabled():
        page.locator("#previous-page-button").click()


def ui_view_application_details_edit(page: Page, application_id: str):
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    if page.locator("#next-page-button").is_enabled():
        page.locator("#next-page-button").click()

    page.locator(f"#viewDetailsBtn-{application_id}").click()

    page.locator("#editBtn").wait_for(state="visible")
    page.locator(f"#editBtn").click()
    page.wait_for_url(f"{FRONTEND_URL}/license-application-request/edit/{application_id}")


############################################################################
# Payment functions
############################################################################

def ui_skip_payment(page: Page, user: UserContext, application: ApplicationContext, payment: PaymentContext) -> None:
    if not page.url == f"{FRONTEND_URL}/payment/{application.id}":
        page.goto(f"{FRONTEND_URL}/payment/{application.id}")

    page.locator("#payLaterBtn").click()

    page.wait_for_url(f"{FRONTEND_URL}/")


def ui_create_payment(page: Page, user: UserContext, application: ApplicationContext, payment: PaymentContext) -> None:
    if not page.url == f"{FRONTEND_URL}/payment/{application.id}":
        page.goto(f"{FRONTEND_URL}/payment/{application.id}")

    payment.amount = _get_application_fee(application, user.access_token)

    page.locator("#name").fill(payment.name)
    page.locator("#iban").fill(payment.iban)
    page.locator("#bic").fill(payment.bic)

    page.locator("#showSepaMandateBtn").click()
    page.locator("#acceptButton").click()

    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(rf"/applications/{application.id}/payments$",
                                                                   res.url)
    ) as res_info:
        page.locator("#payBtn").click()
    r = res_info.value

    assert r.status == 201, f"Payment creation failed: {r.status} {r.text()}"
    assert application.id == r.json().get(
        "application_id"), f"Payment creation returned invalid application id: {r.status} {r.text()}"
    assert payment.amount == r.json().get(
        "amount"), f"Payment creation returned invalid amount: {r.status} {r.text()}"
    assert r.json().get(
        "payment_status") in PAYMENT_STATUSES, f"Payment create returned invalid status: {r.status} {r.text()}"
    payment.id = r.json().get("id")
    payment.application_id = application.id
    payment.payment_date = r.json().get("payment_date")
    payment.payment_status = r.json().get("status")

    page.wait_for_url(f"{FRONTEND_URL}/payment/{application.id}/done")
    page.locator("#returnToDashboardBtn").click()
    page.wait_for_url(f"{FRONTEND_URL}/")


############################################################################
# Ballot period functions
############################################################################

def ui_create_ballot_period(page, start_date: str, end_date: str) -> BallotPeriodContext:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#handleCreateBallotClick").click()
    page.wait_for_url("/ballot-config")
    page.locator("#ballot_start_date").fill(start_date)
    page.locator("#ballot_end_date").fill(end_date)

    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(r"/ballot-config$", res.url)
    ) as res_info:
        page.locator("#createBallotPeriodBtn").click()
    r = res_info.value
    assert r.status == 201, f"Ballot period creation failed: {r.status} {r.text()}"
    assert r.json().get("id"), f"Ballot period creation returned no id: {r.status} {r.text()}"

    page.locator("#handleCreateBallotClick").wait_for(state="visible")
    return BallotPeriodContext(
        ballot_period_id=int(r.json().get("id")),
        start_date=r.json().get("start_date"),
        end_date=r.json().get("end_date"),
        total_applications=int(r.json().get("total_applications")),
    )


def ui_create_application_documents(page: Page, application_id: int) -> None:
    if not page.url == f"{FRONTEND_URL}/license-document-upload/{application_id}":
        page.goto(f"{FRONTEND_URL}/license-document-upload/{application_id}")

    file = read_file(filepath=TEST_PDF_PATH, mode="rb")

    payload: FilePayload = {
        "name": TEST_PDF_PATH,
        "mimeType": "application/pdf",
        "buffer": file,
    }

    page.locator("#id_proof").set_input_files(payload)
    page.locator("#address_proof").set_input_files(payload)

    with page.expect_response(
            lambda res: res.request.method == "POST" and re.search(r"/process-document$", res.url)
    ) as res_info:
        page.locator("#submitDocumentsBtn").click()
    r = res_info.value

    assert r.status == 200, f"Document upload failed: {r.status} {r.text()}"
    assert application_id == r.json().get(
        "application_id"), f"Document upload returned invalid application id: {r.status} {r.text()}"

    page.wait_for_url(f"{FRONTEND_URL}/payment/{application_id}")


def ui_create_application_documents_later(page: Page, application_id) -> None:
    if not page.url == f"{FRONTEND_URL}/license-document-upload/{application_id}":
        page.goto(f"{FRONTEND_URL}/license-document-upload/{application_id}")

    page.locator("#uploadLaterBtn").click()

    page.wait_for_url(f"{FRONTEND_URL}/")


def ui_create_application_documents_edit(page: Page, application_id: int) -> None:
    if not page.url == f"{FRONTEND_URL}/license-document-upload/{application_id}":
        page.goto(f"{FRONTEND_URL}/license-document-upload/{application_id}")

    page.locator("#editApplicationBtn").click()

    page.wait_for_url(f"{FRONTEND_URL}/license-application-request/edit/{application_id}")


############################################################################
# Dashboard functions
############################################################################

def ui_change_language(page, user: UserContext) -> None:
    language = "de"
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#languageOptionBtn").click()
    page.locator("ul.absolute").wait_for(state="visible")
    page.locator(f"#{language}").click()
    page.locator("ul.absolute").wait_for(state="hidden")

    new_language = _get_language_from_local_storage(page)
    assert new_language == language, f"Language change in local storage failed: expected '{language}', got '{new_language}'"
    user.language = new_language


def ui_visit_contact(page) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#contactLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/contact")


def ui_visit_legal(page) -> None:
    if not page.url == f"{FRONTEND_URL}/":
        page.goto(f"{FRONTEND_URL}/")
    page.locator("#legalLink").click()
    page.wait_for_url(f"{FRONTEND_URL}/legal")


############################################################################
# Synthetic functions
############################################################################

def ui_wait_for_document_verification(
        application: ApplicationContext,
        access_token: str,
        timeout_seconds: int = 120,
        initial_interval: float = 0.2,
        max_interval: float = 2.0,
) -> ApplicationContext:
    deadline = time.monotonic() + timeout_seconds
    interval = initial_interval

    r = None
    while time.monotonic() < deadline:
        application, r = _get_document_verification_status(application, access_token)

        if application.application_status != DOCUMENT_STATUSES.PENDING:
            return application

        # backoff + jitter (to avoid thundering herd)
        jitter = random.uniform(-0.2, 0.2) * interval
        time.sleep(max(0.0, interval + jitter))
        interval = min(max_interval, interval * 1.5)

    # Timeout
    msg = f"Document verification timed out for application {application.id}"
    if r is None:
        raise RuntimeError(msg + ": no response")
    raise RuntimeError(msg + f": {r.status_code} {r.text}")


############################################################################
# Helper functions
############################################################################


def _verify_local_storage_after_login(page, json_response: dict) -> None:
    access_token, refresh_token, expires_in, refresh_expires_in, token_type, is_admin = _get_auth_details_from_local_storage(
        page)
    assert access_token == json_response.get(
        "access_token"), f"Access token in local storage does not match login response"
    assert refresh_token == json_response.get(
        "refresh_token"), f"Refresh token in local storage does not match login response"
    assert expires_in == int(
        json_response.get("expires_in")), f"Expires in in local storage does not match login response"
    assert refresh_expires_in == int(
        json_response.get("refresh_expires_in")), f"Refresh expires in in local storage does not match login response"
    assert token_type == json_response.get("token_type"), f"Token type in local storage does not match login response"
    assert is_admin == bool(json_response.get("is_admin")), f"Is admin in local storage does not match login response"


def _get_auth_details_from_local_storage(page) -> tuple[
    str | None, str | None, int | None, int | None, str | None, bool | None
]:
    access_token = page.evaluate("(k) => window.localStorage.getItem(k)", ACCESS_TOKEN_KEY)
    refresh_token = page.evaluate("(k) => window.localStorage.getItem(k)", REFRESH_TOKEN_KEY)
    access_exp = page.evaluate(
        "(k) => { const v = window.localStorage.getItem(k); const n = parseInt(v ?? '', 10); return Number.isFinite(n) ? n : null; }",
        ACCESS_EXP_KEY, )
    refresh_exp = page.evaluate(
        "(k) => { const v = window.localStorage.getItem(k); const n = parseInt(v ?? '', 10); return Number.isFinite(n) ? n : null; }",
        REFRESH_EXP_KEY, )
    token_type = page.evaluate("(k) => window.localStorage.getItem(k)", TOKEN_TYPE_KEY)
    is_admin = page.evaluate("(k) => window.localStorage.getItem(k) === 'admin'", ROLE_KEY, )

    return access_token, refresh_token, access_exp, refresh_exp, token_type, is_admin


def _get_language_from_local_storage(page) -> str | None:
    return page.evaluate("(k) => window.localStorage.getItem(k)", LANGUAGE_KEY)


def _get_unformatted_amount(formatted: str) -> float:
    s = formatted.strip()

    s = re.sub(r"[^\d,.\-]", "", s)

    # Determine the decimal and thousands separators
    if "." in s and "," in s:
        last_dot = s.rfind(".")
        last_comma = s.rfind(",")
        if last_comma > last_dot:
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(".", "")
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")

    return float(s)


def _get_document_verification_status(application: ApplicationContext, access_token: str) -> \
        tuple[
            ApplicationContext, requests.Response]:
    r = requests.get(
        f"{BACKEND_URL}/applications/{application.id}/documents",
        headers=headers(access_token),
        params={"application_id": application.id},
    )
    assert r.status_code == 200, f"Document status fetch failed: {r.status_code} {r.text}"
    assert application.id == r.json().get(
        "application_id"), f"Document status fetch returned invalid application id: {r.status_code} {r.text}"
    assert r.json().get(
        "status") in DOCUMENT_STATUSES, f"Document status fetch returned invalid status: {r.status_code} {r.text}"
    application.status = r.json().get("status")
    application.rejection_reason = r.json().get("rejection_reason")

    return application, r


def _get_application_fee(application: ApplicationContext, access_token: str) -> float:
    r = requests.get(
        f"{BACKEND_URL}/fees/{application.id}",
        headers=headers(access_token),
        params={"application_id": application.id},
    )
    assert r.status_code == 200, f"Fetching application fees failed: {r.status_code} {r.text}"
    assert application.id == r.json().get(
        "application_id"), f"Fetching application fees returned invalid application id: {r.status_code} {r.text}"
    assert r.json().get("fee_amount") == LICENSE_MAP[
        application.license_type].price, f"Fetching application fees returned invalid amount: {r.json().get('fee_amount')}"
    application.amount = r.json().get("fee_amount")

    return float(r.json().get("fee_amount"))
