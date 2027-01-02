"""The app's window for each screenshot in each language, into build/windows/<code>/<shot>.png.

The real page, in headless Edge, on a stand-in for the bridge: it's told the runs are done, with the pictures
replay_scenes.py makes, and shot. No window opens, and nothing but the words changes between languages. The one thing
drawn is the Windows title bar, which a page doesn't have.

../render.py runs this before it lays out the screenshots.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import time
import wsgiref.simple_server
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "content" / "cities"))

import replay_scenes   # noqa: E402  it also puts src/ on sys.path
from replay_scenes import PICTURES, SCENES   # noqa: E402

from citygen.gui import form, server   # noqa: E402

BUILD = ROOT / "build"
WINDOWS = BUILD / "windows"
EDGE_PROFILE = BUILD / "edge-capture"

# Each screenshot: the scene its pictures come from, the tab showing, and which pieces Extract's switch
# is on.
SHOTS = {
    "promo": ("promo", "build", "houses"),
    "styles": ("styles", "build", "houses"),
    "houses": ("promo", "extract", "houses"),
    "landmarks": ("promo", "extract", "landmarks"),
}
WIDTH, HEIGHT = 1266, 880   # the window, the same on every screenshot; the width is the app's
TITLE_BAR = 32
BLANK_BYTES = 200_000   # a window with nothing drawn is far smaller than this, and any real one far larger
# Stands in for the user's own path, which has no place on a screenshot.
WORLD_PATH = "C:\\MC\\saves\\CityGen"


def extraction():
    """The Extract tab as the bridge would describe it."""
    return {
        "worldPath": WORLD_PATH,
        "worldName": "",
        "sampleWorld": True,
        "worldReady": True,
        "sourceVersion": "26.1",
        "versions": ["auto", "26.1"],
        "targetVersion": "auto",
        "areas": {"house": True, "landmark": True},
        "roads": "modern",
        "roadChoices": ["modern", "medieval", "own"],
    }


def boot(name, language):
    scene = json.loads(SCENES.read_text(encoding="utf-8"))[name]
    return {
        "algo": {"seed": scene["seed"], "algo": form.form_values(scene.get("algo"))},
        "form": form.form_spec(),
        "language": language,
        "extraction": extraction(),
        "sheets": None,
        "gates": {"extract": True, "build": True},
    }


# Injected at the end of the page: the bridge's stand-in, then every run reported finished.
STAND_IN = """
<style>
  body { padding-top: %(bar)dpx; }
  .title-bar { position: fixed; top: 0; right: 0; display: flex; z-index: 9; color: var(--sky-text); }
  .title-bar svg { width: 46px; height: %(bar)dpx; }
  /* A finished window, not one on its way there. The clouds hold still, each where its own delay puts it, so the same
     words make the same picture, and git sees no change in en/'s. */
  .page > * { animation: none !important; }
  .cloud { animation-play-state: paused !important; }
  * { transition: none !important; }
</style>
<!-- In the page, so its load waits for them, and the viewers have them at once. -->
<img hidden src="/scene/%(scene)s/roads.png"><img hidden src="/scene/%(scene)s/houses.png">
<img hidden src="/scene/%(scene)s/landmarks.png">
<img hidden src="/scene/%(scene)s/city-render.png">
<div class="title-bar">
  <svg viewBox="0 0 46 32"><path d="M18 16h10" stroke="currentColor"/></svg>
  <svg viewBox="0 0 46 32"><rect x="18.500" y="11.500" width="9" height="9" rx="1" fill="none" stroke="currentColor"/></svg>
  <svg viewBox="0 0 46 32"><path d="M18 11l10 10M28 11L18 21" stroke="currentColor"/></svg>
</div>
<script>
  const BOOT = %(boot)s;
  const PICTURE = (name) => ({ src: `/scene/%(scene)s/${name}.png` });
  window.pywebview = { api: { bootstrap: async () => BOOT, save_algo: async () => {}, show_city: async (state) => ({ state }) } };
  // The run bars at once, without their glide.
  const set = ProgressBar.prototype.set;
  ProgressBar.prototype.set = function (value) {
    set.call(this, value);
    if (this.segments.length) { this.shown = this.target; this.render(); }
  };
  window.addEventListener("load", () => {
    window.dispatchEvent(new Event("pywebviewready"));
    const started = setInterval(() => {
      if (!document.body.classList.contains("ready")) return;
      clearInterval(started);
      finish("extract", { roads: PICTURE("roads"), houses: PICTURE("houses"), landmarks: PICTURE("landmarks") });
      document.querySelector('#extract .plan-switch [data-view="%(view)s"]').click();
      if ("%(tab)s" === "extract") settle();
      else build();
    }, 20);
  });
  function finish(tab, images) {
    citygen.receive("progress", { tab });
    citygen.receive("done", { tab, images });
    citygen.receive("finished", { tab, gates: BOOT.gates });
  }
  // The plan first, as in the app: the render that takes its place is fitted by its land too.
  async function build() {
    document.querySelector('.step[data-tab="build"]').click();
    document.querySelector('#build .plan-switch [data-view="city"]').click();
    citygen.receive("scene", {
      plan: "/scene/%(scene)s/plan.json", sheet: "/scene/%(scene)s/pieces.png", building: false,
    });
    while (!document.querySelector(".city-scene .plan.city")) await fetch("/tick");
    finish("build", { city: PICTURE("city-render") });
    while (document.querySelector(".city-scene")) await fetch("/tick");
    settle();
  }
  // Edge's clock for the shot skips ahead of a picture being decoded, but stops for a request. So ask, again and again,
  // until the tab's viewer holds its picture, and a few times more for them to fit and paint.
  async function settle() {
    const shown = () => document.querySelectorAll(".page:not([hidden]) .viewer.has-image:not([hidden])").length === 1
      && !document.querySelector(".viewer-layer.loading");
    while (!shown()) await fetch("/tick");
    for (let n = 0; n < 5; n += 1) await fetch("/tick");
  }
</script>
"""


def app(environ, start_response):
    """The page with the stand-in, for ``?shot=&language=``; the scenes' pictures; and the rest as the app serves it."""
    path = environ.get("PATH_INFO", "/")
    if path == "/tick":
        time.sleep(0.05)
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [b""]
    if path.startswith("/scene/"):
        picture = PICTURES.joinpath(*path.split("/")[2:])
        start_response("200 OK", [("Content-Type", "image/png")])
        return [picture.read_bytes()]
    if path != "/":
        return server.app(environ, start_response)
    query = parse_qs(environ.get("QUERY_STRING", ""))
    shot, language = query["shot"][0], query["language"][0]
    name, tab, view = SHOTS[shot]
    inject = STAND_IN % {"bar": TITLE_BAR, "boot": json.dumps(boot(name, language)), "scene": name, "tab": tab, "view": view}
    page = (server.STATIC / "index.html").read_text(encoding="utf-8").replace("</body>", inject + "</body>")
    body = page.encode("utf-8")
    start_response("200 OK", [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body)))])
    return [body]


class _Quiet(wsgiref.simple_server.WSGIRequestHandler):
    def log_message(self, *_args):
        pass


def capture(edge, languages):
    scenes = dict.fromkeys(scene for scene, *_rest in SHOTS.values())
    missing = [scene for scene in scenes if not (PICTURES / scene / "plan.json").is_file()]   # the last file written
    if missing:
        replay_scenes.main(missing)

    httpd = wsgiref.simple_server.make_server("127.0.0.1", 0, app, handler_class=_Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    shutil.rmtree(WINDOWS, ignore_errors=True)
    try:
        for language in languages:
            (WINDOWS / language).mkdir(parents=True)
            for shot in SHOTS:
                file = WINDOWS / language / f"{shot}.png"
                # --virtual-time-budget lets the pictures load and the page settle, without waiting in real time. On a
                # busy computer Edge can still shoot the page before it has drawn, so a blank window is shot again.
                for _attempt in range(3):
                    subprocess.run([
                        edge, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={EDGE_PROFILE}",
                        "--force-device-scale-factor=2", f"--window-size={WIDTH},{HEIGHT}", "--virtual-time-budget=20000",
                        "--run-all-compositor-stages-before-draw",
                        f"--screenshot={file}", f"http://127.0.0.1:{httpd.server_port}/?shot={shot}&language={language}",
                    ], check=False, capture_output=True)
                    if file.is_file() and file.stat().st_size > BLANK_BYTES:
                        break
                else:
                    raise SystemExit(f"Edge didn't write {file}, or left it blank.")
            print(f"windows/{language}", flush=True)
    finally:
        httpd.shutdown()
