from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..config import ChatGPTHandoffSettings
from ..exceptions import MarketEngineError


class BrowserAutomationError(MarketEngineError):
    """ChatGPT browser automation could not safely complete a send."""


class BrowserBusyError(BrowserAutomationError):
    """The active ChatGPT conversation is still generating a response."""


@dataclass(frozen=True, slots=True)
class BrowserSendResult:
    status: str
    conversation_url: str | None
    details: dict[str, Any]


class ChatGPTWebSender:
    def __init__(self, settings: ChatGPTHandoffSettings) -> None:
        self.settings = settings
        self._playwright: Any = None
        self._context: Any = None

    def _start(self) -> None:
        if self._context is not None:
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise BrowserAutomationError(
                "Playwright is not installed. Install the optional browser dependency with "
                "python -m pip install -e '.[web]' and then run "
                "python -m playwright install chromium."
            ) from exc
        profile = Path(self.settings.browser_profile_dir)
        profile.mkdir(parents=True, exist_ok=True)
        self._playwright = sync_playwright().start()
        launch_options: dict[str, Any] = {
            "user_data_dir": str(profile.resolve()),
            "headless": self.settings.browser_headless,
            "viewport": {"width": 1400, "height": 900},
        }
        if self.settings.browser_channel != "chromium":
            launch_options["channel"] = self.settings.browser_channel
        self._context = self._playwright.chromium.launch_persistent_context(**launch_options)

    def _page(self) -> Any:
        self._start()
        pages = self._context.pages
        for page in pages:
            if self._trusted_chatgpt_url(page.url):
                return page
        return pages[0] if pages else self._context.new_page()

    @staticmethod
    def _trusted_chatgpt_url(value: str | None) -> bool:
        if not value:
            return False
        parsed = urlparse(value)
        return parsed.scheme == "https" and parsed.hostname == "chatgpt.com"

    def _find_composer(self, page: Any) -> Any | None:
        timeout_ms = self.settings.send_timeout_seconds * 1000
        selectors = (
            "#prompt-textarea",
            "div[contenteditable='true'][data-virtualkeyboard='true']",
            "div[contenteditable='true']",
        )
        for selector in selectors:
            locator = page.locator(selector).first
            try:
                locator.wait_for(state="visible", timeout=timeout_ms)
                return locator
            except Exception:
                continue
        return None

    def login(self) -> None:
        page = self._page()
        page.goto(self.settings.chatgpt_url, wait_until="domcontentloaded")
        print(
            "Login ke ChatGPT pada browser khusus yang terbuka "
            f"(channel={self.settings.browser_channel})."
        )
        input("Setelah composer ChatGPT terlihat, tekan Enter di terminal ini...")
        if self._find_composer(page) is None:
            raise BrowserAutomationError(
                "Composer ChatGPT tidak ditemukan. Login belum selesai atau halaman meminta "
                "verifikasi manual."
            )

    def send(
        self,
        prompt: str,
        dispatch_id: str,
        conversation_url: str | None,
        start_new_chat: bool,
    ) -> BrowserSendResult:
        page = self._page()
        target = self.settings.chatgpt_url
        if not start_new_chat and self._trusted_chatgpt_url(conversation_url):
            target = str(conversation_url)
        clicked = False
        try:
            if page.url.rstrip("/") != target.rstrip("/"):
                page.goto(target, wait_until="domcontentloaded")
            stop_button = page.locator("button[data-testid='stop-button']").first
            if stop_button.count() and stop_button.is_visible():
                raise BrowserBusyError("ChatGPT masih membuat jawaban sebelumnya")
            composer = self._find_composer(page)
            if composer is None:
                raise BrowserAutomationError(
                    "Composer ChatGPT tidak ditemukan; login ulang atau pemeriksaan halaman "
                    "diperlukan. Automation tidak akan melewati challenge secara otomatis."
                )
            composer.fill(prompt)
            send_button = page.locator("button[data-testid='send-button']").first
            if send_button.count() and send_button.is_visible() and send_button.is_enabled():
                send_button.click()
            else:
                composer.press("Enter")
            clicked = True
            timeout_ms = self.settings.send_timeout_seconds * 1000
            page.locator("[data-message-author-role='user']").filter(
                has_text=dispatch_id
            ).last.wait_for(state="visible", timeout=timeout_ms)
            current_url = page.url if self._trusted_chatgpt_url(page.url) else None
            return BrowserSendResult(
                "SENT",
                current_url,
                {
                    "verified_by": "visible_user_message",
                    "response_captured": False,
                    "browser_channel": self.settings.browser_channel,
                },
            )
        except BrowserBusyError:
            raise
        except Exception as exc:
            if clicked:
                return BrowserSendResult(
                    "UNKNOWN",
                    page.url if self._trusted_chatgpt_url(page.url) else conversation_url,
                    {"error": str(exc), "send_click_may_have_succeeded": True},
                )
            if isinstance(exc, BrowserAutomationError):
                raise
            raise BrowserAutomationError(str(exc)) from exc

    def close(self) -> None:
        if self._context is not None:
            self._context.close()
            self._context = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None

    def __enter__(self) -> ChatGPTWebSender:
        self._start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()
