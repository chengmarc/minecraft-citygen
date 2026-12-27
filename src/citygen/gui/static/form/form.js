// The Build tab's form: header selectors, the advanced toggle, the grouped knobs.

"use strict";

class AlgoControls {
  constructor(root, form, onChange) {
    this.fields = {};   // each knob's input or select
    this.seed = "";
    this.onChange = onChange;
    this.toggle = $(".disclosure", root);
    this.panel = $(".advanced", root);
    this.toggle.addEventListener("click", () => {
      this.setAdvanced(!this.advanced);
      onChange();
    });

    for (const { name, options } of form.selectors) {
      const select = make("select", { data: { textTitle: `form.knobs.${name}.tip` } }, ...options.map(
        (value) => make("option", { value, data: { text: `form.options.${name}.${value}` } }),
      ));
      $(".selectors", root).append(make("div", { className: "field" }, this.label(name, select), select));
    }
    for (const { code, fields } of form.groups) {   // no heading shown: named for screen readers
      $(".advanced-inner", root).append(make("fieldset", { data: { textLabel: `form.groups.${code}` } }, ...fields.map(
        (spec) => this.row(spec),
      )));
    }
    translate(root);
  }

  /** Make ``input`` the knob ``name``'s, and return its label. */
  label(name, input) {
    this.fields[name] = input;
    input.id = `build-${name}`;
    input.addEventListener("input", this.onChange);
    return make("label", { htmlFor: input.id, data: { text: `form.knobs.${name}.label` } });
  }

  row({ name, kind, min, max }) {
    const row = (input, control) => make(
      "div", { className: "form-row", data: { textTitle: `form.knobs.${name}.tip` } }, this.label(name, input), control,
    );
    if (kind === "text") {
      const input = make("input", { type: "text" });
      if (name in TEXT.form.placeholders) input.dataset.textPlaceholder = `form.placeholders.${name}`;
      return row(input, input);
    }
    const input = make("input", { type: "range", step: 1, min, max });
    const track = make("div", { className: "slider-track" }, input);
    const output = make("output");
    track.style.setProperty("--ticks", max - min);
    input.show = () => {
      output.value = input.value;
      input.style.setProperty("--fill", `${((input.value - min) / (max - min)) * 100}%`);
    };
    input.addEventListener("input", input.show);
    return row(input, make("div", { className: "slider" }, track, output));
  }

  get advanced() {
    return this.toggle.ariaExpanded === "true";
  }

  setAdvanced(visible) {
    this.toggle.ariaExpanded = visible;
    $("span", this.toggle).dataset.text = visible ? "form.fewer" : "form.more";
    translate(this.toggle);
    this.panel.classList.toggle("open", visible);
    this.panel.inert = !visible;   // closed, its fields can't take focus
  }

  state() {
    const algo = Object.fromEntries(Object.entries(this.fields).map(([name, input]) => [name, input.value.trim()]));
    return { advanced: this.advanced, seed: this.seed, algo };
  }

  setState({ advanced, seed, algo }) {
    this.setAdvanced(Boolean(advanced));
    this.seed = String(seed ?? "");
    for (const [name, value] of Object.entries(algo ?? {})) {
      if (!(name in this.fields)) continue;
      this.fields[name].value = value;
      this.fields[name].show?.();
    }
  }
}
