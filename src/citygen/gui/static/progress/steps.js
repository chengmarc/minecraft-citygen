// Each tab's run bar: a hand-tuned weight per step its run reports, where each report puts the bar, and the bar's
// segments.
// Everything is keyed by tab (``extract``, ``build``), then by the step codes each tab's run reports (see
// ``run`` in citygen.step1_extract and citygen.step2_build), which Python passes on as they
// come: ``{step, completed, total, detail}``. The bar runs from 0 to 100. A report becomes where the bar jumps, where
// it creeps toward until the next report, and the words that stand in for the running segment's name (or null).

"use strict";

// Construction reports each of its eight steps (citygen.step2_build.CONSTRUCT_STEPS) by index as it starts it,
// and a fraction more on the way to the next;
// the language files word each one (TEXT.stepDetails.build.construct).
// The first four work out what goes where, which showing the city has done by the time it's built: no share of the bar.
const CONSTRUCT_WEIGHTS = [0, 0, 0, 0, 25, 5, 4, 19];

// What Extract says it's doing (TEXT.stepDetails.extract), by the step it reports: for each kind of piece, looking for
// them, copying them, drawing them, then arranging them, which a sheet's step goes on to.
const EXTRACT_DETAILS = {
  scan_roads: 0, road_pieces: 1, road_sheet: 2,
  scan_houses: 4, house_pieces: 5, house_sheet: 6,
  scan_landmarks: 8, landmark_pieces: 9, landmark_sheet: 10,
};

// Between reports the bar creeps toward the next milestone: up to ``headroom`` of the way there, moving every ``tickMs``
// by this share of what's left.
// A long stretch with nothing to report is crept over more slowly, so the bar doesn't get there early and stand still.
const CREEP_RATE = 0.10;
const CREEP_SHARE = 0.4;   // percent of the run a tick, at most

const RUN_STEPS = {
  extract: {
    weights: {
      scan_roads: 1, road_pieces: 1, road_sheet: 3,
      scan_houses: 3, house_pieces: 11, house_sheet: 14,
      scan_landmarks: 6, landmark_pieces: 36, landmark_sheet: 25,
    },
    segments: [["roads", 3], ["houses", 3], ["landmarks", 3]],
    headroom: 0.90,
    tickMs: 120,
  },
  build: {
    weights: {
      ...Object.fromEntries(CONSTRUCT_WEIGHTS.map((weight, n) => [`construct.${n}`, weight])), render: 7, world: 40,
    },
    // Construction's eight steps grouped: all up to the trees; the schematic. Then the render and the world export.
    segments: [["buildings", 7], ["schematic", 1], ["render", 1], ["world", 1]],
    headroom: 0.90,
    tickMs: 120,
  },
};

/** Where step ``index`` of ``weights`` starts, in percent of the run. */
function stepStart(weights, index) {
  const total = weights.reduce((sum, weight) => sum + weight, 0) || 1;
  return (weights.slice(0, index).reduce((sum, weight) => sum + weight, 0) / total) * 100;
}

/** Tab ``tab``'s run-bar segments, in step order: ``{code, start, end}`` in percent of the run (the language files
 *  name each code). A tab without ``segments`` has one per step. */
function runSegments(tab) {
  const { weights, segments } = RUN_STEPS[tab];
  const values = Object.values(weights);
  let index = 0;
  return (segments ?? Object.keys(weights).map((code) => [code, 1])).map(([code, count]) => {
    const span = { code, start: stepStart(values, index), end: stepStart(values, index + count) };
    index += count;
    return span;
  });
}

/** ``{value, softTarget}`` for ``completed`` of ``total`` through step ``index``; at its end, no soft target. */
function stepPosition(run, index, completed, total) {
  const weights = Object.values(run.weights);
  const start = stepStart(weights, index);
  const end = stepStart(weights, index + 1);
  total = total > 0 ? total : 1;
  completed = Math.min(Math.max(completed, 0), total);
  const value = start + (completed / total) * (end - start);
  if (completed >= total) return { value, softTarget: null };
  const next = start + ((completed + 1) / total) * (end - start);
  return { value, softTarget: value + (next - value) * run.headroom };
}

/** A run's report on tab ``tab``, as the bar's milestone: ``{value, softTarget, tickMs, creepRate, detail}``.
 *  Construction reports ``completed`` as the index of the step it's in, out of eight, and how far through it. */
function runReport(tab, { step, completed, total }) {
  const run = RUN_STEPS[tab];
  const steps = Object.keys(run.weights);
  const creep = { tickMs: run.tickMs, creepRate: CREEP_RATE };
  const moving = (position) => {
    const ahead = (position.softTarget ?? position.value) - position.value;
    return { ...position, ...creep, creepRate: Math.min(CREEP_RATE, CREEP_SHARE / Math.max(ahead, 1)) };
  };
  if (step === "construct") {
    const done = completed >= CONSTRUCT_WEIGHTS.length;
    const current = Math.min(Math.floor(completed), CONSTRUCT_WEIGHTS.length - 1);
    const index = steps.indexOf(`construct.${current}`);
    const position = stepPosition(run, index, done ? 1 : completed - current, 1);
    if (completed > current) position.softTarget = null;   // it's being told how far it is
    return { ...moving(position), detail: done ? null : TEXT.stepDetails.build.construct[current] };
  }
  let detail = null;
  if (step in EXTRACT_DETAILS) {
    // A sheet reports each of its n pieces twice, drawn and arranged, and its end: 2n + 1 (tools/contact_sheet.py).
    const arranging = step.endsWith("_sheet") && completed >= (total - 1) / 2;
    detail = TEXT.stepDetails.extract[EXTRACT_DETAILS[step] + (arranging ? 1 : 0)];
  }
  return { ...moving(stepPosition(run, steps.indexOf(step), completed, total)), detail };
}
