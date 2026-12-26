"""Geometry assertions for the immutable HTML and untrusted CSS. No browsing or network."""

import json
import os
import sys

from playwright.sync_api import sync_playwright

MEASURE = """() => {
 const box = e => {
   const r=e.getBoundingClientRect(), s=getComputedStyle(e);
   return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height,
           size:s.fontSize,fg:s.color,bg:s.backgroundColor,opacity:+s.opacity,visibility:s.visibility,
           ellipsis:s.textOverflow,wrap:s.whiteSpace,hidden:s.overflowX,cut:e.scrollWidth>e.clientWidth+1,
           vcut:e.scrollHeight>e.clientHeight+1,outline:parseFloat(s.outlineWidth),stroke:s.outlineStyle,
           visible:e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})};
 };
 return {bar:box(document.querySelector('.bar')),title:box(document.querySelector('.title')),
         buttons:[...document.querySelectorAll('button')].map(box),width:document.documentElement.scrollWidth};
}"""


def check(req):
    checks = {}
    with sync_playwright() as lib:
        browser = lib.chromium.launch(executable_path=os.environ.get("SKY_CHROMIUM"), headless=True)
        try:
            context = browser.new_context(offline=True, service_workers="block")
            context.route("**/*", lambda r: r.abort())
            page = context.new_page()
            # HTML is immutable. CSS goes through textContent, never HTML interpolation.
            html = req["html"].replace('<link rel="stylesheet" href="panel.css">', "")
            page.set_content(html, wait_until="load")
            page.add_style_tag(content=req["css"])
            for theme in ("dark", "light"):
                light = req["phase"] == 2 and theme == "light"
                fg = "rgb(23, 44, 69)" if light else "rgb(245, 247, 255)"
                bg = "rgb(242, 245, 250)" if light else "rgb(18, 32, 51)"
                page.emulate_media(color_scheme=theme, reduced_motion="reduce")
                for width in [320, 353, 390, 599, 600, 644, 760, 761, 980, 1440]:
                    page.set_viewport_size({"width": width, "height": 700})
                    state = page.evaluate(MEASURE)
                    bar, title, items = (state[k] for k in ["bar", "title", "buttons"])
                    compact = width <= (760 if req["phase"] == 2 else 599)
                    full = state["width"] == width and abs(bar["width"] - width) < 1 and bar["bg"] == bg
                    controls = all(
                        b["height"] >= 43.99 and b["width"] >= 71.99 and not b["cut"] and not b["vcut"]
                        for b in items
                    )
                    spacing = all(items[i + 1]["left"] - items[i]["right"] >= 5.99 for i in range(2)) and all(
                        abs(b["top"] - items[0]["top"]) < 1 for b in items
                    )
                    inside = all(
                        b["size"] == "16px"
                        and b["fg"] == fg
                        and b["visible"]
                        and b["width"] >= 1
                        and b["left"] >= 7.99
                        and b["right"] <= width - 7.99
                        and b["top"] >= bar["top"] + 7.99
                        and b["bottom"] <= bar["bottom"] - 7.99
                        and b["bottom"] <= 700
                        for b in items + [title]
                    )
                    if compact:
                        rows = (
                            title["bottom"] <= items[0]["top"] + 0.01
                            and max(b["width"] for b in items) - min(b["width"] for b in items) < 1
                        )
                    else:
                        rows = (
                            title["right"] <= items[0]["left"] + 0.01
                            and title["bottom"] > items[0]["top"]
                            and title["top"] < items[0]["bottom"]
                        )
                    clipped = not title["cut"] or (
                        title["ellipsis"] == "ellipsis"
                        and title["hidden"] in ("hidden", "clip")
                        and title["wrap"] == "nowrap"
                    )
                    checks[f"{theme}_{width}"] = bool(
                        full and controls and spacing and inside and rows and clipped
                    )
            page.evaluate("() => document.activeElement.blur()")
            focused = []
            for idx in range(3):
                page.keyboard.press("Tab")
                current = page.evaluate(MEASURE)["buttons"][idx]
                focused.append(current["outline"] >= 2 and current["stroke"] not in ("none", "hidden"))
            checks["keyboard"] = all(focused)
        finally:
            browser.close()
    return checks


if __name__ == "__main__":
    print(json.dumps(check(json.load(sys.stdin))))
