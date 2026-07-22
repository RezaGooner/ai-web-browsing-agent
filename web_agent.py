import json
from collections.abc import Callable
from typing import Any
from urllib.parse import quote_plus

from openai import OpenAI
from playwright.sync_api import Browser, Page, Playwright
from playwright.sync_api import sync_playwright

from config import (
    BASE_URL,
    MAX_LINKS_COUNT,
    MAX_PAGE_TEXT_LENGTH,
    MAX_STEPS,
    MODEL,
    OPENAI_API_KEY,
    SEARCH_ENGINES,
)


StatusCallback = Callable[[str], None]


class WebAgent:
    TOOLS = [
        {
            "type": "function",
            "function": {
                "name": "navigate",
                "description": "رفتن به یک URL مشخص در مرورگر",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {
                            "type": "string",
                            "description": (
                                "آدرس کامل صفحه شامل http یا https"
                            ),
                        }
                    },
                    "required": ["url"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_web",
                "description": (
                    "جستجوی یک عبارت در موتور جستجوی "
                    "انتخاب شده و بازگرداندن متن صفحه نتایج"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "عبارت موردنظر برای جستجو",
                        }
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "click",
                "description": (
                    "کلیک روی یک عنصر صفحه با CSS selector"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "selector": {
                            "type": "string",
                            "description": "CSS selector عنصر موردنظر",
                        }
                    },
                    "required": ["selector"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "type_text",
                "description": (
                    "نوشتن متن داخل input یا textarea "
                    "با CSS selector"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "selector": {
                            "type": "string",
                            "description": "CSS selector ورودی",
                        },
                        "text": {
                            "type": "string",
                            "description": "متنی که باید نوشته شود",
                        },
                        "submit": {
                            "type": "boolean",
                            "description": (
                                "اگر true باشد پس از نوشتن "
                                "Enter زده می‌شود"
                            ),
                        },
                    },
                    "required": [
                        "selector",
                        "text",
                    ],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_page_text",
                "description": "خواندن متن صفحه فعلی",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_links",
                "description": "استخراج لینک های صفحه فعلی",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "finish",
                "description": (
                    "وقتی هدف کاربر کامل انجام شد، "
                    "نتیجه نهایی را با این ابزار برگردان"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "result": {
                            "type": "string",
                            "description": (
                                "پاسخ نهایی کامل همراه با "
                                "اطلاعات و لینک‌های مهم"
                            ),
                        }
                    },
                    "required": ["result"],
                    "additionalProperties": False,
                },
            },
        },
    ]

    def __init__(
        self,
        headless: bool = False,
        search_engine: str = "DuckDuckGo",
        status_callback: StatusCallback | None = None,
    ):
        if not OPENAI_API_KEY:
            raise RuntimeError(
                "متغیر OPENAI_API_KEY تنظیم نشده است.\n\n"
                "فایل .env را کنار برنامه بسازید و بنویسید:\n"
                "OPENAI_API_KEY=کلید_شما"
            )

        if not BASE_URL or BASE_URL == "YOUR_BASE_URL":
            raise RuntimeError(
                "آدرس OPENAI_BASE_URL معتبر نیست.\n\n"
                "مقدار صحیح را در فایل .env قرار دهید."
            )

        if search_engine not in SEARCH_ENGINES:
            search_engine = "DuckDuckGo"

        self.search_engine = search_engine
        self.status_callback = status_callback

        self.client = OpenAI(
            api_key=OPENAI_API_KEY,
            base_url=BASE_URL,
        )

        self._pw: Playwright | None = None
        self.browser: Browser | None = None
        self.page: Page | None = None

        self._start_browser(headless)

    def _start_browser(self, headless: bool) -> None:
        try:
            self._notify("در حال راه‌اندازی ...")

            self._pw = sync_playwright().start()

            self._notify("در حال باز کردن مرورگر...")

            try:
                self.browser = self._pw.chromium.launch(
                    headless=headless,
                    channel="chrome",
                )

                self._notify("مرورگر Google Chrome اجرا شد.")

            except Exception:
                self._notify(
                    "Chrome سیستم اجرا نشد؛ "
                    "در حال استفاده از Chromium..."
                )

                self.browser = self._pw.chromium.launch(
                    headless=headless,
                )

                self._notify("مرورگر Chromium اجرا شد.")

            self.page = self.browser.new_page(
                viewport={
                    "width": 1280,
                    "height": 850,
                }
            )

            self.page.set_default_timeout(10000)
            self.page.set_default_navigation_timeout(30000)

        except Exception:
            self.close()
            raise

    def _notify(self, message: str) -> None:
        if self.status_callback is None:
            return

        try:
            self.status_callback(message)
        except Exception:
            pass

    def _require_page(self) -> Page:
        if self.page is None:
            raise RuntimeError(
                "صفحه مرورگر راه‌اندازی نشده است."
            )

        return self.page

    def close(self) -> None:
        if self.browser is not None:
            try:
                self.browser.close()
            except Exception:
                pass
            finally:
                self.browser = None
                self.page = None

        if self._pw is not None:
            try:
                self._pw.stop()
            except Exception:
                pass
            finally:
                self._pw = None

    def tool_navigate(self, url: str) -> str:
        page = self._require_page()

        url = url.strip()

        if not url.startswith(("http://", "https://")):
            raise ValueError(
                "آدرس باید با http:// یا https:// شروع شود."
            )

        self._notify(f"در حال رفتن به آدرس: {url}")

        page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=30000,
        )

        return f"به آدرس زیر رفتم:\n{page.url}"

    def tool_click(self, selector: str) -> str:
        page = self._require_page()

        self._notify(f"در حال کلیک روی: {selector}")

        page.click(
            selector,
            timeout=10000,
        )

        page.wait_for_timeout(800)

        return (
            "روی عنصر با selector زیر کلیک شد:\n"
            f"{selector}"
        )

    def tool_type(
        self,
        selector: str,
        text: str,
        submit: bool = False,
    ) -> str:
        page = self._require_page()

        self._notify(f"در حال نوشتن متن در: {selector}")

        page.fill(
            selector,
            text,
            timeout=10000,
        )

        if submit:
            page.press(selector, "Enter")
            page.wait_for_timeout(1000)

        return (
            f"متن در selector زیر نوشته شد:\n"
            f"{selector}\n\n"
            f"متن:\n{text}"
        )

    def tool_get_page_text(self) -> str:
        page = self._require_page()

        self._notify("در حال خواندن محتوای صفحه...")

        try:
            text = page.inner_text(
                "body",
                timeout=10000,
            )
        except Exception:
            text = page.content()

        text = text.strip()

        if not text:
            return "(متنی در صفحه پیدا نشد.)"

        if len(text) > MAX_PAGE_TEXT_LENGTH:
            text = text[:MAX_PAGE_TEXT_LENGTH]
            text += (
                "\n\n"
                "[ادامه متن به‌دلیل محدودیت طول حذف شد.]"
            )

        return text

    def tool_get_links(self) -> str:
        page = self._require_page()

        self._notify("در حال استخراج لینک‌های صفحه...")

        links = page.eval_on_selector_all(
            "a[href]",
            """
            (elements, maxCount) => elements
                .slice(0, maxCount)
                .map(element => ({
                    text: (element.innerText || "")
                        .trim()
                        .slice(0, 120),
                    href: element.href
                }))
                .filter(item => item.href)
            """,
            MAX_LINKS_COUNT,
        )

        return json.dumps(
            links,
            ensure_ascii=False,
            indent=2,
        )

    def tool_search_web(self, query: str) -> str:
        page = self._require_page()

        query = query.strip()

        if not query:
            raise ValueError(
                "عبارت جستجو نمی‌تواند خالی باشد."
            )

        engine_info = SEARCH_ENGINES[self.search_engine]
        encoded_query = quote_plus(query)

        search_url = engine_info["url"].format(
            query=encoded_query
        )

        self._notify(
            f"در حال جستجوی  «{query}» "
            f"در {self.search_engine}..."
        )

        page.goto(
            search_url,
            wait_until="domcontentloaded",
            timeout=30000,
        )

        page.wait_for_timeout(800)

        page_text = self.tool_get_page_text()

        return (
            f"موتور جستجو: {self.search_engine}\n"
            f"عبارت جستجو: {query}\n"
            f"آدرس نتایج: {page.url}\n\n"
            f"محتوای نتایج:\n{page_text}"
        )

    def _dispatch(
        self,
        name: str,
        arguments: dict[str, Any],
    ) -> str:
        """اجرای ابزار درخواست شده توسط مدل."""

        try:
            if name == "navigate":
                return self.tool_navigate(arguments["url"])

            if name == "search_web":
                return self.tool_search_web(
                    arguments["query"]
                )

            if name == "click":
                return self.tool_click(
                    arguments["selector"]
                )

            if name == "type_text":
                return self.tool_type(
                    selector=arguments["selector"],
                    text=arguments["text"],
                    submit=arguments.get(
                        "submit",
                        False,
                    ),
                )

            if name == "get_page_text":
                return self.tool_get_page_text()

            if name == "get_links":
                return self.tool_get_links()

            return f"ابزار ناشناخته است: {name}"

        except KeyError as error:
            return (
                f"پارامتر ضروری برای ابزار {name} "
                f"ارسال نشده است: {error}"
            )

        except Exception as error:
            return (
                f"خطا هنگام اجرای ابزار {name}:\n"
                f"{type(error).__name__}: {error}"
            )

    def run_task(self, instruction: str) -> str:
        instruction = instruction.strip()

        if not instruction:
            raise ValueError(
                "دستور جستجو نمی‌تواند خالی باشد."
            )

        system_message = {
            "role": "system",
            "content": (
                "تو یک عامل خودکار و دقیق مرورگر هستی. "
                f"موتور جست‌وجوی انتخاب‌شده توسط کاربر "
                f"{self.search_engine} است. "
                "هدف کاربر را با استفاده از ابزارهای navigate، "
                "search_web، click، type_text، get_page_text و "
                "get_links قدم‌به‌قدم انجام بده. "
                "برای جست‌وجوی عمومی حتماً از search_web استفاده کن. "
                "قبل از کلیک یا تایپ، در صورت نیاز ابتدا متن یا "
                "لینک‌های صفحه را بررسی کن. "
                "اطلاعات تأییدنشده را حدس نزن. "
                "در نتیجه نهایی لینک منابع مهم را نیز قرار بده. "
                "وقتی هدف کامل شد حتماً ابزار finish را صدا بزن."
                "نتایج باید بروز باشد و بر اساس تاریخ امروز به تقویم خورشیدی باشد."
                "حتما بررسی کن که تاریخ امروز چیست و بر اساس آن نتایج را نمایش بده."
                "برای تاریخ امروز میتوانی از سایت time.ir استفاده کنی"
            ),
        }

        messages: list[dict[str, Any]] = [
            system_message,
            {
                "role": "user",
                "content": instruction,
            },
        ]

        for step in range(1, MAX_STEPS + 1):
            self._notify(
                f"در حال تحلیل مرحله {step} "
                f"از {MAX_STEPS}..."
            )

            response = self.client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=self.TOOLS,
                tool_choice="auto",
            )

            if not response.choices:
                return "API هیچ پاسخی برنگرداند."

            message = response.choices[0].message

            messages.append(
                message.model_dump(exclude_none=True)
            )

            if not message.tool_calls:
                if message.content:
                    return message.content

                return "(پاسخی از مدل دریافت نشد.)"

            finish_result: str | None = None

            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name

                try:
                    raw_arguments = (
                        tool_call.function.arguments or "{}"
                    )

                    arguments = json.loads(raw_arguments)

                    if not isinstance(arguments, dict):
                        arguments = {}

                except json.JSONDecodeError as error:
                    result_text = (
                        "آرگومان ابزار JSON معتبر نیست:\n"
                        f"{error}"
                    )

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": result_text,
                        }
                    )

                    continue

                if tool_name == "finish":
                    finish_result = str(
                        arguments.get(
                            "result",
                            "کار با موفقیت تمام شد.",
                        )
                    )

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": finish_result,
                        }
                    )

                    continue

                self._notify(
                    f"در حال اجرای ابزار: {tool_name}"
                )

                result_text = self._dispatch(
                    tool_name,
                    arguments,
                )

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result_text,
                    }
                )

            if finish_result is not None:
                self._notify(
                    "عملیات با موفقیت تمام شد."
                )

                return finish_result

        return (
            f"عامل پس از {MAX_STEPS} مرحله به نتیجه نهایی نرسید. "
            "ممکن است درخواست بیش‌ازحد پیچیده باشد یا وب‌سایت "
            "محدودیت خودکارسازی داشته باشد."
        )
