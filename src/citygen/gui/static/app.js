// The app: two tabs over the numbered pipeline. Python (gui/bridge.py) owns the settings and the runs; the page
// draws them, calls ``window.pywebview.api``, and hears back through ``citygen.receive(event, payload)``.

"use strict";

const citygen = {
  handlers: {},
  receive(event, payload) {
    this.handlers[event]?.(payload);
  },
};
window.citygen = citygen;

/** One tab's run (its steps in the ground strip), its action button, and whether it's running. */
class TabRun {
  constructor(tab, button, step) {
    this.tab = tab;
    this.ground = $(`.ground-run[data-tab="${tab}"]`);   // shown while its tab is
    const named = runSegments(tab).map(({ code, start, end }) => ({ label: TEXT.segments[tab][code], start, end }));
    this.progress = new ProgressBar($(".progress", this.ground), { segments: named });
    this.button = button;
    this.step = step;
    this.running = false;
    this.ready = false;
  }

  get text() {
    return TEXT.tabs[this.tab];
  }

  /** The language changed: the bar's steps get their new names. */
  relabel() {
    this.progress.setLabels(runSegments(this.tab).map(({ code }) => TEXT.segments[this.tab][code]));
  }

  /** Whether the run can start, from Python: Extract needs its world and areas, the others the assets. */
  setGate(ready) {
    this.ready = ready;
    this.refresh();
  }

  refresh() {
    this.button.disabled = this.running || !this.ready;
    this.button.title = this.ready ? this.text.ready : this.text.blocked;
  }

  /** Back to bare ground: nothing of the run is done. */
  clear() {
    this.ground.classList.remove("active");
    this.progress.reset();
  }

  /** The run is done already, from an earlier launch. */
  alreadyDone() {
    this.ground.classList.add("active");
    this.progress.finish();
  }

  /** Call ``start()``, which answers ``{error}`` if the run couldn't start. */
  async run(start) {
    this.running = true;
    this.refresh();
    const answer = await start();
    if (answer && answer.error) {
      this.running = false;
      this.refresh();
      showError(describeError(answer.error, this.tab));
    }
    return answer || {};
  }

  /** A ``progress`` event: the first, with no step, starts the run; each report after it moves the bar (steps.js),
   *  and the step under way says what it's doing, where there's a word for it, or its own name. */
  progressEvent(payload) {
    this.ground.classList.add("active");
    if (!("step" in payload)) {
      this.progress.start();
      this.progress.setDetail(this.text.preparing);
      return;
    }
    const report = runReport(this.tab, payload);
    this.progress.setDetail(report.detail || null);
    this.progress.milestone(report);
  }

  done() {
    this.progress.setDetail(null);
    this.progress.finish();
    this.step.classList.add("done");
  }

  failed(payload) {
    const failure = describeFailure(this.tab, payload);
    this.progress.setDetail(failure.title);
    showError(failure);
  }

  finished() {
    this.progress.stop();
    this.running = false;
    this.refresh();
  }
}

function setUpTabs() {
  const tabs = $$(".step");
  for (const tab of tabs) {
    tab.addEventListener("click", () => {
      for (const other of tabs) {
        const selected = other === tab;
        other.setAttribute("aria-selected", String(selected));
        $(`#${other.dataset.tab}`).hidden = !selected;
        $(`.ground-run[data-tab="${other.dataset.tab}"]`).classList.toggle("current", selected);
      }
    });
  }
}

/** A viewer's switch: ``onView(view)`` as one of its buttons is pressed. Returns what shows a view from code. */
function setUpSwitch(root, onView) {
  const buttons = $$("button", root);
  const show = (view) => {
    for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.view === view));
    onView(view);
  };
  for (const button of buttons) button.addEventListener("click", () => show(button.dataset.view));
  return show;
}

// The tutorial's folder on the website, where it isn't named as the app's language.
const TUTORIAL = { en: "", zh: "zh-CN/", pt: "pt-BR/" };

async function start() {
  const api = window.pywebview.api;
  const boot = await api.bootstrap();
  await useLanguage(boot.language in LANGUAGES ? boot.language : systemLanguage());
  setUpTabs();

  const viewers = Object.fromEntries(
    ["roads", "houses", "landmarks", "city-render"].map((name) => [name, new ImageViewer($(`#viewer-${name}`))]),
  );
  const steps = Object.fromEntries($$(".step").map((step) => [step.dataset.tab, step]));
  const runs = {
    extract: new TabRun("extract", $("#extract-button"), steps.extract),
    build: new TabRun("build", $('#build [data-action="run"]'), steps.build),
  };
  const setGates = (gates) => {
    for (const [tab, ready] of Object.entries(gates)) runs[tab].setGate(ready);
    steps.extract.classList.toggle("done", gates.build);   // the extracted assets are there
    $('#build [data-action="fresh"]').disabled = !gates.build || runs.build.running;
  };

  // --- Extract
  const worldName = $("#world-name");
  const sourceVersion = $("#source-version");
  const targetVersion = $("#target-version");
  const regionMap = new RegionMap($("#region-dialog"), api);

  const showExtraction = ({ extraction, gates }) => {
    const code = document.documentElement.lang;
    $("#tutorial-link").href = `https://citygen.chengmarc.com/${TUTORIAL[code] ?? `${code}/`}tutorial/`;
    worldName.value = extraction.sampleWorld ? TEXT.page.worlds.sample : extraction.worldName;
    worldName.title = extraction.worldPath;
    sourceVersion.value = extraction.sourceVersion;
    targetVersion.replaceChildren(
      ...extraction.versions.map((value) => new Option(value === "auto" ? TEXT.autoVersion : value, value)),
    );
    targetVersion.value = extraction.targetVersion;
    for (const card of $$(".area-card")) {
      const selected = extraction.areas[card.dataset.area];
      card.classList.toggle("selected", selected);
      $(".area-state", card).textContent = selected ? TEXT.areaSelected : TEXT.areaNotSelected;
      $("button", card).disabled = !extraction.worldReady;
    }
    setGates(gates);
  };
  showExtraction(boot);

  targetVersion.addEventListener("change", async () => showExtraction(await api.set_target_version(targetVersion.value)));

  /** While a run uses the world and its files, they can't be changed for another's. */
  const holdWorld = () => {
    const held = runs.extract.running || runs.build.running;
    const extractDock = $("#extract .dock");
    extractDock.classList.toggle("held", held);
    $(".areas", extractDock).inert = held;
    $("#browse-button").disabled = held;
  };

  // Browse to a world, or back to the sample one.
  const worldAnswer = (answer) => {
    if (answer.warning) showError(describeError(answer.warning, "extract"));
    if (answer.changed) {
      // a new world: its artifacts were cleared, so nothing is done yet
      Object.values(shows.extract).forEach((viewer) => viewer.reset());
      runs.extract.clear();
      cityChanged();
      viewers["city-render"].reset();
    }
    showExtraction(answer);
  };
  const worldList = new WorldList($("#worlds-dialog"), api, worldAnswer);
  citygen.handlers.worlds = (payload) => worldList.receive(payload);
  $("#browse-button").addEventListener("click", () => worldList.find());

  for (const card of $$(".area-card")) {
    const key = card.dataset.area;
    $("button", card).addEventListener("click", async () => {
      const bounds = await api.area_bounds(key);
      regionMap.open(TEXT.areaTitles[key], bounds, async (start, end) => {
        showExtraction(await api.set_area(key, start, end));
        if (JSON.stringify([start, end]) !== JSON.stringify([bounds.start, bounds.end])) runs.extract.clear();   // to extract again
      });
    });
  }

  // The roads, the houses or the landmarks. A run shows each as it gets to it, until one is picked by hand.
  let following = false;
  const showPieces = setUpSwitch($("#extract .plan-switch"), (view) => {
    for (const [name, viewer] of Object.entries(shows.extract)) viewer.root.hidden = name !== view;
  });
  $("#extract .plan-switch").addEventListener("click", () => { following = false; });

  runs.extract.button.addEventListener("click", () => {
    following = true;
    showPieces("roads");
    runs.extract.run(() => api.run_extract()).then(holdWorld);
    holdWorld();
  });

  // --- Build: the city of the settings is shown as they change, and built when it's asked for.
  const dock = $("#build .dock");
  /** While a city is built, what would make it another one can't be used. */
  function holdDock(held) {
    dock.classList.toggle("held", held);
    for (const part of $$(".selectors, .disclosure", dock)) part.inert = held;
    $(".advanced", dock).inert = held || $(".disclosure", dock).getAttribute("aria-expanded") !== "true";
    $('[data-action="fresh"]', dock).disabled = held || !runs.build.ready;
  }
  let shown = false;   // whether the city on show is the one of the pieces and settings there are
  let showTimer = null;
  let saveTimer = null;
  /** Another city is on its way, or it's here: until then, neither the one on show nor the buttons can be used. */
  const setBusy = (busy) => {
    viewers["city-render"].setBusy(busy);
    for (const button of $$(".btn.big", dock)) button.disabled = busy || !runs.build.ready || runs.build.running;
  };
  let built = false;   // whether the city on show has been built: then there's nothing to build, but a world to open
  const setBuilt = (now) => {
    built = now;
    $(".icon", runs.build.button).className = `icon icon-${built ? "folder" : "render"}`;
    $("span", runs.build.button).dataset.text = built ? "page.build.open" : "page.build.run";
    translate(runs.build.button);
    runs.build.refresh();
    if (built) runs.build.button.title = TEXT.page.build.openTip;
  };
  const showCity = async (fresh = false) => {
    clearTimeout(showTimer);
    if (!runs.build.ready || runs.build.running) return;
    shown = true;
    setBusy(true);
    const answer = await api.show_city(form.state(), fresh);
    if (answer.error) {
      setBusy(false);
      showError(describeError(answer.error, "build"));
    } else form.setState(answer.state);   // the seed
  };
  /** The city on show isn't what a build would make any more: show the one that is, if the tab's open. */
  function cityChanged(wait = 0) {
    shown = false;
    setBuilt(false);
    clearTimeout(showTimer);
    steps.build.classList.remove("done");
    runs.build.clear();
    if (!$("#build").hidden) showTimer = setTimeout(showCity, wait);
  }
  let settings = "";   // the form's, as last seen: opening its panel changes nothing in the city
  const seen = () => JSON.stringify(form.state().algo);
  const form = new AlgoControls(dock, boot.form, () => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => api.save_algo(form.state()), 150);
    if (seen() !== settings) cityChanged(350);
    settings = seen();
  });
  form.setState(boot.algo);
  settings = seen();
  steps.build.addEventListener("click", () => { if (!shown) showCity(); });
  $('#build [data-action="fresh"]').addEventListener("click", () => {
    cityChanged();
    showCity(true);
  });

  // The plan's streets or the whole city: it stays as it's set, for the next city too.
  setUpSwitch($("#build .plan-switch"), (view) => {
    viewers["city-render"].root.classList.toggle("show-streets", view === "streets");
  });

  runs.build.button.addEventListener("click", async () => {
    if (built) {
      const answer = await api.show_world();
      if (answer.error) showError(describeError(answer.error, "build"));
      return;
    }
    clearTimeout(showTimer);
    shown = true;
    const state = form.state();
    holdDock(true);
    viewers["city-render"].setBusy(true);
    runs.build.run(() => api.run_build(state)).then((answer) => {
      if (!answer.error) return;
      holdWorld();
      holdDock(false);
      setBusy(false);
    });
    holdWorld();
  });

  // --- What the runs report
  const shows = {
    extract: { roads: viewers.roads, houses: viewers.houses, landmarks: viewers.landmarks },
    build: { city: viewers["city-render"] },
  };

  // --- The language: in place, as a reload would lose the pictures and any run under way
  const language = $("#language");
  language.append(...Object.entries(LANGUAGES).map(([code, name]) => new Option(name, code)));
  language.value = document.documentElement.lang;
  language.addEventListener("change", async () => {
    await useLanguage(language.value);
    Object.values(runs).forEach((run) => run.relabel());
    showExtraction(await api.set_language(language.value));
    setBuilt(built);
  });

  Object.assign(citygen.handlers, {
    progress: (payload) => runs[payload.tab].progressEvent(payload),
    // A city: the settings', or the one being built, to put up as the run goes.
    scene: (payload) => {
      const run = runs[payload.tab];
      const progress = payload.building ? () => (run.running ? run.progress.value / 100 : 1) : undefined;
      shows[payload.tab][payload.viewer].startScene(payload, progress).catch((error) => console.warn(error)).finally(() => setBusy(false));
    },
    // Extract's pieces, as each one is rendered.
    piece: (payload) => {
      if (following && payload.index === 1) showPieces(payload.viewer);
      if (payload.src) shows[payload.tab][payload.viewer].addPiece(payload.index, payload.src);
    },
    done: (payload) => {
      runs[payload.tab].done();
      if (payload.tab === "build") {
        setBusy(false);
        setBuilt(true);
      }
      for (const [name, image] of Object.entries(payload.images)) shows[payload.tab][name].load(image);
    },
    failed: (payload) => {
      Object.values(shows[payload.tab]).forEach((viewer) => viewer.stopScene());
      if (payload.tab === "build") setBusy(false);
      runs[payload.tab].failed(payload);
      if (!runs[payload.tab].running) runs[payload.tab].clear();   // a city that couldn't be shown: no run of its own
    },
    finished: (payload) => {
      runs[payload.tab].finished();
      holdWorld();
      setGates(payload.gates);
      if (payload.tab === "build") {
        holdDock(false);
        setBuilt(built);   // its tip, over the run's
      }
      if (payload.tab === "extract") cityChanged();
    },
    worldMap: (payload) => regionMap.receive(payload),
  });

  // The last launch's pieces, if they're still what there is to extract: straight to the city.
  if (boot.sheets) {
    for (const [name, sheet] of Object.entries(boot.sheets)) shows.extract[name].load(sheet);
    runs.extract.alreadyDone();
    steps.build.click();
  }

  document.body.classList.add("ready");
}

window.addEventListener("pywebviewready", start);
