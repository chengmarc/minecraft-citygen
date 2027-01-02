// The app: two tabs over the numbered pipeline. Python (gui/bridge.py) owns the settings and the runs; the page
// draws them, calls ``window.pywebview.api``, and hears back through ``citygen.receive(event, payload)``.

"use strict";

const handlers = {};   // what start() does with each of Python's events
window.citygen = { receive: (event, payload) => handlers[event]?.(payload) };

/** A viewer's switch: ``onView(view)`` as one of its buttons is pressed. Returns what shows a view from code. */
function setUpSwitch(root, onView) {
  const buttons = $$("button", root);
  const show = (view) => {
    for (const button of buttons) button.ariaPressed = button.dataset.view === view;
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
  const areas = Object.fromEntries(Object.keys(boot.extraction.areas).map((key) => {
    const card = $("#area-card").content.firstElementChild.cloneNode(true);
    card.dataset.area = key;
    card.dataset.textTitle = `page.areas.${key}.tip`;
    $("h3", card).dataset.text = `page.areas.${key}.name`;
    $(".areas .disclosure").before(card);
    return [key, card];
  }));
  await useLanguage(boot.language in LANGUAGES ? boot.language : systemLanguage());

  const viewers = Object.fromEntries(
    ["roads", "houses", "landmarks", "city"].map((name) => [name, new ImageViewer($(`#viewer-${name}`))]),
  );
  const steps = Object.fromEntries($$(".step").map((step) => [step.dataset.tab, step]));
  const grounds = Object.fromEntries($$(".ground-run").map((ground) => [ground.dataset.tab, ground]));
  // Each tab's run: its bar and its button, whether it's going, and from Python, whether it can: Extract needs its
  // world and an area, Build the extracted pieces.
  const runs = {
    extract: { bar: new ProgressBar(grounds.extract, "extract"), button: $("#extract-button"), running: false },
    build: { bar: new ProgressBar(grounds.build, "build"), button: $('#build [data-action="run"]'), running: false },
  };
  for (const cancel of $$('dialog [data-action="cancel"]')) cancel.addEventListener("click", () => cancel.closest("dialog").close());
  for (const [tab, step] of Object.entries(steps)) {
    step.addEventListener("click", () => {
      for (const other of Object.keys(steps)) {
        steps[other].ariaSelected = other === tab;
        $(`#${other}`).hidden = other !== tab;
        grounds[other].classList.toggle("current", other === tab);
      }
    });
  }

  // --- What can be used, and what's done
  const dock = $("#build .dock");
  let busy = false;    // another city is on its way: until it's here, neither the one on show nor the buttons can be used
  let built = false;   // whether the city on show has been built: then there's nothing to build, but a world to open
  let shown = false;   // whether the city on show is the one of the pieces and settings there are

  /** Draw all of it, after any of it changes. */
  function draw() {
    for (const [tab, { button, running, ready }] of Object.entries(runs)) {
      button.disabled = running || !ready;
      button.title = TEXT.tabs[tab][ready ? "ready" : "blocked"];
    }
    const { button, running, ready } = runs.build;
    button.disabled ||= busy;
    if (built) button.title = TEXT.page.build.openTip;
    $(".icon", button).className = `icon icon-${built ? "folder" : "render"}`;
    $("span", button).dataset.text = built ? "page.build.open" : "page.build.run";
    translate(button);
    $('[data-action="fresh"]', dock).disabled = running || !ready || busy;
    viewers.city.setBusy(busy);
    steps.extract.classList.toggle("done", ready);
    steps.build.classList.toggle("done", built);

    // While a city is built, what would make it another one can't be used.
    dock.classList.toggle("held", running);
    for (const part of $$(".selectors, .disclosure", dock)) part.inert = running;
    $(".advanced", dock).inert = running || $(".disclosure", dock).ariaExpanded !== "true";
    // While a run uses the world and its files, they can't be changed for another's.
    const held = running || runs.extract.running;
    $("#extract .dock").classList.toggle("held", held);
    $(".areas").inert = held;
    $("#extract .advanced").inert = held || $("#extract .disclosure").ariaExpanded !== "true";
    $("#browse-button").disabled = held;
  }

  function setGates(gates) {
    for (const [tab, ready] of Object.entries(gates)) runs[tab].ready = ready;
    draw();
  }

  /** Start tab ``tab``'s run by ``begin()``, which answers ``{error}`` if it couldn't. */
  async function run(tab, begin) {
    runs[tab].running = true;
    draw();
    const { error } = await begin();
    if (!error) return;
    runs[tab].running = false;
    if (tab === "build") busy = false;
    draw();
    showError(describeError(error, tab));
  }

  // --- Extract
  const targetVersion = $("#target-version");
  const regionMap = new RegionMap($("#region-dialog"), api);
  const roads = $("#roads");
  let chosenRoads = null;   // the roads in use, whatever the list shows while the map's open

  function showExtraction({ extraction, gates }) {
    const code = document.documentElement.lang;
    $("#tutorial-link").href = `https://citygen.chengmarc.com/${TUTORIAL[code] ?? `${code}/`}tutorial/`;
    $("#world-name").value = extraction.sampleWorld ? TEXT.page.worlds.sample : extraction.worldName;
    $("#world-name").title = extraction.worldPath;
    $("#source-version").value = extraction.sourceVersion;
    targetVersion.replaceChildren(
      ...extraction.versions.map((value) => new Option(value === "auto" ? TEXT.autoVersion : value, value)),
    );
    targetVersion.value = extraction.targetVersion;
    for (const [key, card] of Object.entries(areas)) {
      const selected = extraction.areas[key];
      card.classList.toggle("selected", selected);
      $(".area-state", card).textContent = selected ? TEXT.areaSelected : TEXT.areaNotSelected;
      $("button", card).disabled = !extraction.worldReady;
      // No area, no pieces to see.
      const view = $(`#extract .plan-switch [data-view="${key}s"]`);
      view.disabled = !selected;
      if (!selected && view.ariaPressed === "true") showPieces("roads");
    }
    chosenRoads = extraction.roads;
    roads.replaceChildren(...extraction.roadChoices.map((name) => new Option(TEXT.page.roads[name], name)));
    roads.value = chosenRoads;
    $('[value="own"]', roads).disabled = !extraction.worldReady;
    $("#road-area-button").hidden = chosenRoads !== "own";
    setGates(gates);
  }
  targetVersion.addEventListener("change", async () => showExtraction(await api.set_target_version(targetVersion.value)));

  // Browse to a world, or back to the sample one.
  const worldList = new WorldList($("#worlds-dialog"), api, (answer) => {
    if (answer.warning) showError(describeError(answer.warning, "extract"));
    if (answer.changed) {   // a new world: its artifacts were cleared, so nothing is done yet
      runs.extract.bar.reset();
      cityChanged();
      Object.values(viewers).forEach((viewer) => viewer.reset());
    }
    showExtraction(answer);
  });
  $("#browse-button").addEventListener("click", () => worldList.find());

  async function chooseArea(key) {
    const bounds = await api.area_bounds(key);
    const before = chosenRoads;
    regionMap.open(TEXT.areaTitles[key], bounds, async (start, end) => {
      showExtraction(await api.set_area(key, start, end));
      const same = JSON.stringify([start, end]) === JSON.stringify([bounds.start, bounds.end]) && chosenRoads === before;
      if (!same) runs.extract.bar.reset();   // to extract again
    });
  }
  for (const [key, card] of Object.entries(areas)) $("button", card).addEventListener("click", () => chooseArea(key));

  // The roads: those that come with the app, or one's own, which need their area. Left without one, they stay as they were.
  roads.addEventListener("change", async () => {
    if (roads.value === "own") chooseArea("road");
    else {
      showExtraction(await api.set_roads(roads.value));
      runs.extract.bar.reset();
    }
  });
  $("#road-area-button").addEventListener("click", () => chooseArea("road"));
  $("#region-dialog").addEventListener("close", () => { roads.value = chosenRoads; });
  setUpDisclosure($("#extract .disclosure"), $("#extract .advanced"))(boot.extraction.roads !== boot.extraction.roadChoices[0]);

  // The roads, the houses or the landmarks. A run shows each as it gets to it, until one is picked by hand.
  let following = false;
  const pieces = $("#extract .plan-switch");
  const showPieces = setUpSwitch(pieces, (view) => {
    for (const { dataset } of $$("button", pieces)) viewers[dataset.view].root.hidden = dataset.view !== view;
  });
  pieces.addEventListener("click", () => { following = false; });
  showExtraction(boot);

  runs.extract.button.addEventListener("click", () => {
    following = true;
    showPieces("roads");
    run("extract", () => api.run_extract());
  });

  // --- Build: the city of the settings is shown as they change, and built when it's asked for.
  let showTimer = null;
  let saveTimer = null;

  async function showCity(fresh = false) {
    clearTimeout(showTimer);
    if (!runs.build.ready || runs.build.running) return;
    shown = busy = true;
    draw();
    const answer = await api.show_city(form.state(), fresh);
    if (answer.error) {
      busy = false;
      draw();
      showError(describeError(answer.error, "build"));
    } else form.setState(answer.state);   // the seed
  }

  /** The city on show isn't what a build would make any more: show the one that is, if the tab's open. */
  function cityChanged(wait = 0) {
    shown = built = false;
    runs.build.bar.reset();
    draw();
    clearTimeout(showTimer);
    if (!$("#build").hidden) showTimer = setTimeout(showCity, wait);
  }

  const seen = () => JSON.stringify(form.state().algo);
  const form = new AlgoControls(dock, boot.form, () => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => api.save_algo(form.state()), 150);
    if (seen() !== settings) cityChanged(350);
    settings = seen();
  });
  form.setState(boot.algo);
  let settings = seen();   // the form's, as last seen: opening its panel changes nothing in the city
  steps.build.addEventListener("click", () => { if (!shown) showCity(); });
  $('[data-action="fresh"]', dock).addEventListener("click", () => {
    cityChanged();
    showCity(true);
  });

  // The plan's streets or the whole city: it stays as it's set, for the next city too.
  setUpSwitch($("#build .plan-switch"), (view) => viewers.city.root.classList.toggle("show-streets", view === "streets"));

  runs.build.button.addEventListener("click", async () => {
    if (built) {
      const { error } = await api.show_world();
      if (error) showError(describeError(error, "build"));
      return;
    }
    clearTimeout(showTimer);
    shown = busy = true;
    run("build", () => api.run_build(form.state()));
  });

  // --- The language: in place, as a reload would lose the pictures and any run under way
  const language = $("#language");
  language.append(...Object.entries(LANGUAGES).map(([code, name]) => new Option(name, code)));
  language.value = document.documentElement.lang;
  language.addEventListener("change", async () => {
    await useLanguage(language.value);
    Object.values(runs).forEach(({ bar }) => bar.render());
    showExtraction(await api.set_language(language.value));
  });

  // --- What Python reports
  Object.assign(handlers, {
    // The first, with no step, starts the run; each after it moves the bar.
    progress: (payload) => {
      const { bar } = runs[payload.tab];
      if ("step" in payload) bar.report(payload);
      else bar.jump(0, TEXT.tabs[payload.tab].preparing);
    },
    // A city: the settings', or the one being built, to put up as the run goes.
    scene: async (payload) => {
      const { build } = runs;
      const progress = payload.building ? () => (build.running ? build.bar.value / 100 : 1) : undefined;
      await viewers.city.startScene(payload, progress).catch((error) => console.warn(error));
      busy = false;
      draw();
    },
    // Extract's pieces, as each one is rendered.
    piece: ({ viewer, index, src }) => {
      if (following && index === 1) showPieces(viewer);
      if (src) viewers[viewer].addPiece(index, src);
    },
    done: ({ tab, images }) => {
      runs[tab].bar.jump(100);
      if (tab === "build") {
        busy = false;
        built = true;
      }
      draw();
      for (const [name, image] of Object.entries(images)) viewers[name].load(image);
    },
    failed: ({ tab, ...payload }) => {
      const { bar, running } = runs[tab];
      const failure = describeFailure(tab, payload);
      if (tab === "build") {
        viewers.city.scene?.stop();   // it stays as far as it got
        busy = false;
        draw();
      }
      bar.detail = failure.title;
      bar.render();
      if (!running) bar.reset();   // a city that couldn't be shown: no run of its own
      showError(failure);
    },
    finished: ({ tab, gates }) => {
      runs[tab].bar.stop();
      runs[tab].running = false;
      setGates(gates);
      if (tab === "extract") cityChanged();
    },
    worlds: (payload) => worldList.receive(payload),
    worldMap: (payload) => regionMap.receive(payload),
  });

  // The last launch's pieces, if they're still what there is to extract: straight to the city.
  if (boot.sheets) {
    for (const [name, sheet] of Object.entries(boot.sheets)) viewers[name].load(sheet);
    runs.extract.bar.jump(100);
    steps.build.click();
  }

  document.body.classList.add("ready");
}

window.addEventListener("pywebviewready", start);
