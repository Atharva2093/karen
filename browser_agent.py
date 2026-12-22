# KAREN Browser Automation Agent - Core Primitives & Confirmation Gate
import os
import re
import json
import asyncio
import datetime
from urllib.parse import urlparse
from pydantic import BaseModel, Field
from typing import List, Optional

class BrowserAction(BaseModel):
    action_type: str = Field(
        description="The action type to perform. Allowed values: 'navigate', 'click', 'type', 'press_enter', 'scroll', 'done', 'fail'."
    )
    target_id: Optional[str] = Field(
        None,
        description="The data-karen-id / data-jarvis-id of the element to interact with (for click, type, press_enter)."
    )
    parameter: Optional[str] = Field(
        None,
        description="The URL for 'navigate', or the text value to input for 'type', or scroll direction ('up', 'down') for 'scroll', or message/result summary for 'done'/'fail'."
    )
    explanation: str = Field(
        description="A short explanation of what this action does and why you are taking it."
    )

def is_web_url(url) -> bool:
    """True only for http(s) URLs; keeps the agent away from file:// and browser internals."""
    if not url:
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)

class BrowserAgent:
    def __init__(self):
        self.playwright = None
        self.browser_context = None
        self.page = None
        self.user_data_dir = os.path.expanduser("~/.config/chromium")
        self.fallback_data_dir = os.path.expanduser("~/.config/jarvis-browser-profile")

    async def start(self):
        """Start the browser with persistent context, automatically falling back to an isolated profile if locked."""
        from playwright.async_api import async_playwright
        self.playwright = await async_playwright().start()
        
        executable_path = "/usr/bin/chromium-browser" if os.path.exists("/usr/bin/chromium-browser") else None
        os.makedirs(self.fallback_data_dir, exist_ok=True)
        
        # 1. Attempt primary profile first
        try:
            print(f"[BrowserAgent] Attempting to launch Chromium with primary profile: {self.user_data_dir}")
            self.browser_context = await self.playwright.chromium.launch_persistent_context(
                user_data_dir=self.user_data_dir,
                executable_path=executable_path,
                headless=False,
                args=[
                    "--window-title=KAREN Controlled Browser",
                    "--disable-gpu-program-cache"
                ]
            )
            self.page = self.browser_context.pages[0] if self.browser_context.pages else await self.browser_context.new_page()
            await self._inject_visual_banner()
            return {"success": True, "method": "primary_profile"}
        except Exception as primary_e:
            print(f"[BrowserAgent] Primary profile launch failed/locked: {str(primary_e)}. Falling back to isolated automation profile.")
            
            # 2. Gracefully fall back to isolated automation profile
            try:
                self.browser_context = await self.playwright.chromium.launch_persistent_context(
                    user_data_dir=self.fallback_data_dir,
                    executable_path=executable_path,
                    headless=False,
                    args=[
                        "--window-title=KAREN Automation Browser",
                        "--disable-gpu-program-cache"
                    ]
                )
                self.page = self.browser_context.pages[0] if self.browser_context.pages else await self.browser_context.new_page()
                await self._inject_visual_banner()
                return {"success": True, "method": "isolated_profile", "notice": "Operating in isolated automation profile."}
            except Exception as fallback_e:
                print(f"[BrowserAgent] Fallback automation profile failed: {str(fallback_e)}")
                if self.playwright:
                    await self.playwright.stop()
                return {"success": False, "error": f"Failed to launch browser automation session: {str(fallback_e)}"}

    async def _inject_visual_banner(self):
        """Injects a visible banner in the page to show it is controlled by KAREN."""
        if not self.page:
            return
        try:
            banner_js = """
            if (!document.getElementById('karen-control-banner') && !document.getElementById('jarvis-control-banner')) {
                const banner = document.createElement('div');
                banner.id = 'karen-control-banner';
                banner.style.position = 'fixed';
                banner.style.top = '0';
                banner.style.left = '0';
                banner.style.width = '100%';
                banner.style.background = 'rgba(0, 240, 255, 0.9)';
                banner.style.color = '#05070a';
                banner.style.textAlign = 'center';
                banner.style.padding = '5px 0';
                banner.style.fontSize = '12px';
                banner.style.fontWeight = 'bold';
                banner.style.fontFamily = 'monospace';
                banner.style.zIndex = '999999';
                banner.style.boxShadow = '0 2px 10px rgba(0,240,255,0.4)';
                banner.style.pointerEvents = 'none';
                banner.innerText = '🤖 KAREN ACTIVE AGENT CONTROL SESSION';
                document.body.appendChild(banner);
                document.body.style.marginTop = (parseInt(window.getComputedStyle(document.body).marginTop) + 24) + 'px';
            }
            """
            await self.page.evaluate(banner_js)
        except Exception:
            pass

    async def open_url(self, url):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        if not is_web_url(url):
            return {"success": False, "error": f"Blocked non-web URL: {url}"}
        try:
            await self.page.goto(url, wait_until="load", timeout=15000)
            await self._inject_visual_banner()
            self._write_action_log(f"Navigate to {url}")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def read_page_state(self):
        """Scans the DOM and returns a list of interactive elements + text representation."""
        if not self.page:
            return {"elements": [], "text": "", "url": ""}
        
        dom_script = """
        () => {
            const elements = [];
            const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
            let el;
            while (el = walk.nextNode()) {
                const rect = el.getBoundingClientRect();
                if (rect.width > 0 && rect.height > 0) {
                    const style = window.getComputedStyle(el);
                    if (style.visibility !== 'hidden' && style.display !== 'none') {
                        const tagName = el.tagName.toLowerCase();
                        const role = el.getAttribute('role') || '';
                        const interactiveRoles = ['button', 'radio', 'checkbox', 'listbox', 'option', 'combobox'];
                        const isInteractive = ['button', 'input', 'a', 'select', 'textarea'].includes(tagName) || 
                                              interactiveRoles.includes(role) || 
                                              el.onclick !== null ||
                                              el.getAttribute('onclick') !== null;
                                              
                        if (isInteractive) {
                            let label = el.innerText || el.getAttribute('placeholder') || el.getAttribute('aria-label') || el.getAttribute('title') || el.name || '';
                            if (!label.trim() && el.id) {
                                const labelEl = document.querySelector(`label[for="${el.id}"]`);
                                if (labelEl) label = labelEl.innerText;
                            }
                            label = label.replace(/\\s+/g, ' ').trim();
                            
                            let karenId = el.getAttribute('data-karen-id') || el.getAttribute('data-jarvis-id');
                            if (!karenId) {
                                karenId = 'k-' + Math.random().toString(36).substr(2, 9);
                                el.setAttribute('data-karen-id', karenId);
                                el.setAttribute('data-jarvis-id', karenId);
                            }
                            
                            elements.push({
                                id: karenId,
                                tag: tagName,
                                type: el.getAttribute('type') || '',
                                label: label.substring(0, 100),
                                value: (el.value || '').trim()
                            });
                        }
                    }
                }
            }
            return {
                "elements": elements,
                "text": document.body.innerText.substring(0, 5000),
                "url": window.location.href,
                "title": document.title
            }
        }
        """
        try:
            state = await self.page.evaluate(dom_script)
            return state
        except Exception as e:
            return {"elements": [], "text": f"Error parsing DOM: {str(e)}", "url": "", "title": ""}

    async def click_element(self, target_id):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        try:
            selector = f'[data-karen-id="{target_id}"], [data-jarvis-id="{target_id}"]'
            await self.page.wait_for_selector(selector, timeout=5000)
            
            el_info = await self.page.evaluate("""(sel) => {
                const el = document.querySelector(sel);
                return el ? { tag: el.tagName, label: el.innerText || el.value || '' } : null;
            }""", selector)
            
            await self.page.click(selector)
            await asyncio.sleep(0.5)
            await self._inject_visual_banner()
            
            lbl = el_info.get("label", "") if el_info else ""
            self._write_action_log(f"Click element '{lbl}' (id: {target_id})")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def type_into_field(self, target_id, text):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        try:
            selector = f'[data-karen-id="{target_id}"], [data-jarvis-id="{target_id}"]'
            await self.page.wait_for_selector(selector, timeout=5000)
            
            await self.page.fill(selector, "")
            await self.page.type(selector, text)
            
            self._write_action_log(f"Type '{text}' into field (id: {target_id})")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def scroll(self, direction):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        try:
            if direction.lower() == "down":
                await self.page.evaluate("window.scrollBy(0, window.innerHeight * 0.7);")
            else:
                await self.page.evaluate("window.scrollBy(0, -window.innerHeight * 0.7);")
            self._write_action_log(f"Scroll {direction}")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def press_enter(self, target_id=None):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        try:
            if target_id:
                selector = f'[data-karen-id="{target_id}"], [data-jarvis-id="{target_id}"]'
                await self.page.wait_for_selector(selector, timeout=5000)
                await self.page.press(selector, "Enter")
                self._write_action_log(f"Press Enter on element (id: {target_id})")
            else:
                await self.page.keyboard.press("Enter")
                self._write_action_log("Press Enter globally")
            await asyncio.sleep(0.5)
            await self._inject_visual_banner()
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def capture_screenshot(self, filepath):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            await self.page.screenshot(path=filepath)
            return {"success": True, "path": filepath}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def close(self):
        try:
            if self.browser_context:
                await self.browser_context.close()
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass
        self.browser_context = None
        self.page = None
        self.playwright = None

    def _write_action_log(self, text):
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis.log")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(log_path, "a") as f:
                f.write(f"[{ts}] [BROWSER_AGENT] {text}\n")
        except Exception:
            pass

def classify_action(action_type: str, explanation: str, target_id: str = None, elements: list = None, parameter: str = None) -> str:
    """Classifies an action as SAFE or GATED."""
    gated_keywords = [
        "submit", "send", "pay", "checkout", "confirm", "delete", "remove", 
        "agree", "buy", "purchase", "register", "subscribe", "post", "publish"
    ]
    
    action_type = action_type.lower()
    explanation = explanation.lower()
    
    if action_type in ["submit", "press_enter"]:
        return "GATED"

    # A newline typed into a single-line field submits the form
    if action_type == "type" and parameter and ("\n" in parameter or "\r" in parameter):
        return "GATED"
        
    if any(kw in explanation for kw in gated_keywords):
        return "GATED"
        
    if action_type == "click" and target_id and elements:
        for el in elements:
            if el.get("id") == target_id:
                lbl = el.get("label", "").lower()
                tag = el.get("tag", "").lower()
                el_type = el.get("type", "").lower()
                
                if any(kw in lbl for kw in gated_keywords):
                    return "GATED"
                if tag == "input" and el_type == "submit":
                    return "GATED"
                break
                
    return "SAFE"
