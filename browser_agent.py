# J.A.R.V.I.S. Browser Automation Agent - Core Primitives & Confirmation Gate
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
        description="The action type to perform. Allowed values: 'navigate', 'click', 'type', 'scroll', 'done', 'fail'."
    )
    target_id: Optional[str] = Field(
        None,
        description="The data-jarvis-id of the element to interact with (for click, type)."
    )
    parameter: Optional[str] = Field(
        None,
        description="The URL for 'navigate', or the text value to input for 'type', or scroll direction ('up', 'down') for 'scroll', or message/result summary for 'done'/'fail'."
    )
    explanation: str = Field(
        description="A short explanation of what this action does and why you are taking it."
    )

class BrowserAgent:
    def __init__(self):
        self.playwright = None
        self.browser_context = None
        self.page = None
        self.user_data_dir = os.path.expanduser("~/.config/chromium")
        self.fallback_data_dir = os.path.expanduser("~/.config/jarvis-browser-profile")

    async def start(self):
        """Start the browser with persistent context, falling back if locked."""
        from playwright.async_api import async_playwright
        self.playwright = await async_playwright().start()
        
        # Check if user data dir exists; if not, playwright will initialize it
        # Try primary chromium profile first
        try:
            print(f"[BrowserAgent] Attempting to launch Chromium with profile: {self.user_data_dir}")
            self.browser_context = await self.playwright.chromium.launch_persistent_context(
                user_data_dir=self.user_data_dir,
                headless=False,
                args=[
                    "--window-title=J.A.R.V.I.S. Controlled Browser",
                    "--disable-gpu-program-cache"
                ]
            )
            self.page = self.browser_context.pages[0] if self.browser_context.pages else await self.browser_context.new_page()
            await self._inject_visual_banner()
            return {"success": True, "method": "primary_profile"}
        except Exception as e:
            print(f"[BrowserAgent] Primary profile launch failed or locked: {str(e)}")
            # Fallback to copy or clean profile dir to bypass lock
            try:
                print(f"[BrowserAgent] Launching with fallback profile: {self.fallback_data_dir}")
                os.makedirs(self.fallback_data_dir, exist_ok=True)
                self.browser_context = await self.playwright.chromium.launch_persistent_context(
                    user_data_dir=self.fallback_data_dir,
                    headless=False,
                    args=[
                        "--window-title=J.A.R.V.I.S. Controlled Browser (Fallback)",
                        "--disable-gpu-program-cache"
                    ]
                )
                self.page = self.browser_context.pages[0] if self.browser_context.pages else await self.browser_context.new_page()
                await self._inject_visual_banner()
                return {"success": True, "method": "fallback_profile", "warning": "Primary profile was locked; fallback used."}
            except Exception as fallback_err:
                print(f"[BrowserAgent] Fallback profile launch failed: {str(fallback_err)}")
                if self.playwright:
                    await self.playwright.stop()
                return {"success": False, "error": f"Browser launch failed: {str(fallback_err)}"}

    async def _inject_visual_banner(self):
        """Injects a visible banner in the page to show it is controlled by J.A.R.V.I.S."""
        if not self.page:
            return
        try:
            banner_js = """
            if (!document.getElementById('jarvis-control-banner')) {
                const banner = document.createElement('div');
                banner.id = 'jarvis-control-banner';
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
                banner.innerText = '🤖 J.A.R.V.I.S. ACTIVE AGENT CONTROL SESSION';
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
                        const isInteractive = ['button', 'input', 'a', 'select', 'textarea'].includes(tagName) || 
                                              role === 'button' || 
                                              el.onclick !== null ||
                                              el.getAttribute('onclick') !== null;
                                              
                        if (isInteractive) {
                            let label = el.innerText || el.getAttribute('placeholder') || el.getAttribute('aria-label') || el.getAttribute('title') || el.name || '';
                            if (!label.trim() && el.id) {
                                const labelEl = document.querySelector(`label[for="${el.id}"]`);
                                if (labelEl) label = labelEl.innerText;
                            }
                            label = label.replace(/\\s+/g, ' ').trim();
                            
                            let jarvisId = el.getAttribute('data-jarvis-id');
                            if (!jarvisId) {
                                jarvisId = 'j-' + Math.random().toString(36).substr(2, 9);
                                el.setAttribute('data-jarvis-id', jarvisId);
                            }
                            
                            elements.push({
                                id: jarvisId,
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

    async def click_element(self, jarvis_id):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        try:
            selector = f'[data-jarvis-id="{jarvis_id}"]'
            await self.page.wait_for_selector(selector, timeout=5000)
            
            el_info = await self.page.evaluate("""(sel) => {
                const el = document.querySelector(sel);
                return el ? { tag: el.tagName, label: el.innerText || el.value || '' } : null;
            }""", selector)
            
            await self.page.click(selector)
            await asyncio.sleep(0.5)
            await self._inject_visual_banner()
            
            lbl = el_info.get("label", "") if el_info else ""
            self._write_action_log(f"Click element '{lbl}' (id: {jarvis_id})")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def type_into_field(self, jarvis_id, text):
        if not self.page:
            return {"success": False, "error": "Browser not started"}
        try:
            selector = f'[data-jarvis-id="{jarvis_id}"]'
            await self.page.wait_for_selector(selector, timeout=5000)
            
            await self.page.fill(selector, "")
            await self.page.type(selector, text)
            
            self._write_action_log(f"Type '{text}' into field (id: {jarvis_id})")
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

    async def close(self):
        try:
            if self.browser_context:
                await self.browser_context.close()
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass

    def _write_action_log(self, description):
        log_path = "/home/main/college/friday/jarvis.log"
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] [Source: browser_agent] Action: {description} | Status: SUCCESS | Details: \n"
        try:
            with open(log_path, "a") as f:
                f.write(log_line)
            os.chmod(log_path, 0o600)
        except Exception:
            pass

def classify_action(action_type: str, explanation: str, target_id: str = None, elements: list = None) -> str:
    """Classifies an action as SAFE or GATED."""
    gated_keywords = [
        "submit", "send", "pay", "checkout", "confirm", "delete", "remove", 
        "agree", "buy", "purchase", "register", "subscribe", "post", "publish"
    ]
    
    action_type = action_type.lower()
    explanation = explanation.lower()
    
    if action_type in ["submit", "press_enter"]:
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
