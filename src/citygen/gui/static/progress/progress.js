// A tab's run, in the ground strip: one step per segment of the run (steps.js), joined, with its name inside, ticking
// off as they finish. It jumps to each milestone, then creeps toward the soft target until the next one.
// One fill grows under the steps, so it moves on in one place only; the steps are equal on screen, so it reaches the end
// of each as the run reaches the end of that step's share. The fill glides after the run, and the text follows the fill,
// not the run: a step ticks off as the fill crosses its end, the next takes over then, and the step under way says
// what's happening instead of its name (``detail``), with a spinner in front of it.

"use strict";

class ProgressBar {
  constructor(ground, tab) {
    this.ground = ground;
    this.tab = tab;
    this.root = $(".progress", ground);
    this.fill = make("div", { className: "run-fill" });
    this.segments = runSegments(tab).map((segment) => {
      const text = make("span", { className: "segment-text" });
      const label = make("span", { className: "segment-label" }, make("span", { className: "spinner" }), text);
      return { ...segment, text, element: make("div", { className: "segment" }, label) };
    });
    this.root.append(this.fill, ...this.segments.map(({ element }) => element));
    this.detail = null;   // what the step under way says instead of its name
    this.value = 0;       // how far the run is, in percent
    this.target = 0;      // the same in steps
    this.shown = 0;       // how far the fill is across the steps, as it glides after the run
    this.gliding = false;
    this.render();
  }

  set(value) {
    this.root.classList.toggle("running", value < 100);
    this.value = value;
    this.root.ariaValueNow = Math.round(value);
    this.target = this.segments.reduce((steps, { start, end }) => steps + clamp((value - start) / (end - start), 0, 1), 0);
    this.shown = Math.min(this.shown, this.target);   // a new run: back to the start at once
    this.render();
    if (!this.gliding && this.shown !== this.target) {
      this.gliding = true;
      this.lastFrame = null;
      requestAnimationFrame((now) => this.glide(now));
    }
  }

  /** One frame of the fill gliding after the run: most of the way in ~120ms, and there in the end. */
  glide(now) {
    const dt = now - (this.lastFrame ?? now);
    this.lastFrame = now;
    const gap = this.target - this.shown;
    this.shown = Math.abs(gap) < 0.002 ? this.target : this.shown + gap * Math.min(1, dt / 120);
    this.render();
    this.gliding = this.shown !== this.target;
    if (this.gliding) requestAnimationFrame((next) => this.glide(next));
  }

  /** The fill where it's got to, and the steps' text from it: done behind it, the one it's in under way. */
  render() {
    const { shown, segments } = this;
    const runStep = Math.min(Math.floor(this.target), segments.length - 1);   // the step the run is in
    this.fill.style.width = `${(shown / segments.length) * 100}%`;
    segments.forEach(({ code, element, text }, index) => {
      const done = shown >= index + 1;
      const active = !done && shown >= index;
      element.classList.toggle("done", done);
      element.classList.toggle("active", active);
      // The status is the run's step's: shown once the fill has got there, not on the step it's still finishing.
      text.textContent = active && this.detail && index === runStep ? this.detail : TEXT.segments[this.tab][code];
    });
  }

  /** The run starts, or it's done: ``value`` is 0 or 100. */
  jump(value, detail = null) {
    this.stop();
    this.ground.classList.add("active");
    this.detail = detail;
    this.set(value);
  }

  /** Back to bare ground, as before the first run: no fill, no ticks, nothing under way. */
  reset() {
    this.jump(0);
    this.ground.classList.remove("active");
    this.root.classList.remove("running");
  }

  stop() {
    clearInterval(this.timer);
  }

  /** A run's report: jump to its value (never back), then creep. */
  report(payload) {
    const { value, softTarget, creepRate, detail } = runReport(this.tab, payload);
    this.stop();
    this.detail = detail;
    this.set(Math.max(this.value, value));
    if (softTarget === null) return;
    this.timer = setInterval(() => {
      const remaining = softTarget - this.value;
      if (remaining <= 0) this.stop();
      else this.set(Math.min(this.value + Math.max(0.2, remaining * creepRate), softTarget));
    }, CREEP_TICK_MS);
  }
}
