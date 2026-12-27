// The list of worlds to choose from: those on this PC, as Python finds them (gui/worlds.py), or those in a folder.

"use strict";

class WorldList {
  /** ``onAnswer(answer)`` gets Python's answer once a world or a folder has been chosen. */
  constructor(dialog, api, onAnswer) {
    this.dialog = dialog;
    this.api = api;
    this.onAnswer = onAnswer;
    this.list = $(".world-list", dialog);
    this.status = $(".status", dialog);
    this.search = 0;   // which search the events belong to: a closed list's are over
    $('[data-action="cancel"]', dialog).addEventListener("click", () => dialog.close());
    $('[data-action="folder"]', dialog).addEventListener("click", async () => {
      const answer = await api.browse_world();
      if (answer.worlds) this.show(answer.worlds);
      else if (answer.changed || answer.warning) this.answer(answer);
    });
    dialog.addEventListener("close", () => {
      this.search += 1;
      api.stop_finding_worlds();
    });
  }

  /** Open on the worlds on this PC. */
  find() {
    this.list.replaceChildren();
    this.search += 1;
    this.setStatus(TEXT.page.worlds.searching, true);
    this.dialog.showModal();
    this.api.find_worlds(this.search);
  }

  /** The worlds of one folder, in place of the search's. */
  show(worlds) {
    this.search += 1;
    this.api.stop_finding_worlds();
    this.list.replaceChildren();
    this.add(worlds);
    this.setStatus(TEXT.page.worlds.several, false);
  }

  /** A ``worlds`` event: the sample world, which stays first, some more worlds, or the end of the search. */
  receive({ search, sample, worlds, done }) {
    if (search !== this.search) return;
    if (sample) this.list.prepend(this.row({ ...sample, name: TEXT.page.worlds.sample, played: Infinity }, TEXT.page.worlds.sampleNote));
    if (worlds) this.add(worlds);
    if (done) this.setStatus(this.list.children.length > 1 ? TEXT.page.worlds.done : TEXT.page.worlds.none, false);
  }

  setStatus(text, searching) {
    this.status.textContent = text;
    this.dialog.classList.toggle("searching", searching);
  }

  /** The last played come first, unless the list is being used: then nothing moves, and the new ones go last. */
  add(worlds) {
    const rows = worlds.sort((a, b) => b.played - a.played).map((world) => this.row(world));
    const inUse = this.list.matches(":hover, :focus-within");
    this.list.append(...rows);
    if (!inUse) this.list.append(...[...this.list.children].sort((a, b) => b.dataset.played - a.dataset.played));
  }

  /** A world to choose, with ``note`` in place of when it was played and where it is. */
  row({ path, name, version, played, icon }, note = "") {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "world-row";
    row.dataset.played = played;
    row.title = path;
    const picture = document.createElement(icon ? "img" : "span");
    picture.className = "world-icon";
    if (icon) Object.assign(picture, { src: icon, alt: "" });
    const part = (className, text) => {
      const element = document.createElement("span");
      element.className = className;
      element.textContent = text;
      return element;
    };
    const place = part("world-path-line", "");   // its start is what's cut when it's long (app.css)
    const whole = document.createElement("bdi");
    whole.dir = "ltr";
    whole.textContent = note || path;
    place.append(whole);
    const date = played && !note ? new Date(played).toLocaleDateString(document.documentElement.lang, { dateStyle: "medium" }) : "";
    row.append(
      picture,
      part("world-name", name),
      part("world-facts", [version, date && fill(TEXT.page.worlds.played, { date })].filter(Boolean).join(" · ")),
      place,
    );
    row.addEventListener("click", async () => this.answer(await this.api.choose_world(path)));
    return row;
  }

  answer(answer) {
    this.dialog.close();
    this.onAnswer(answer);
  }
}
