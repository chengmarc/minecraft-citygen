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
const CONSTRUCT_WEIGHTS = [0, 0, 0, 0, 25, 7, 13, 24];

// What Extract says it's doing (TEXT.stepDetails.extract), by the step it reports: for each kind of piece, looking for
// them, copying them, drawing them, then arranging them, which a sheet's step goes on to.
const EXTRACT_DETAILS = {
  scan_roads: 0, road_pieces: 1, road_sheet: 2,
  scan_houses: 4, house_pieces: 5, house_sheet: 6,
  scan_landmarks: 8, landmark_pieces: 9, landmark_sheet: 10,
};

// Between reports the bar creeps toward the next milestone: up to this much of the way there, moving every tick by
// this share of what's left.
// A long stretch with nothing to report is crept over more slowly, so the bar doesn't get there early and stand still.
const CREEP_HEADROOM = 0.90;
const CREEP_TICK_MS = 120;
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
  },
  build: {
    weights: {
      ...Object.fromEntries(CONSTRUCT_WEIGHTS.map((weight, n) => [`construct.${n}`, weight])), render: 4, world: 27,
    },
    // Construction's eight steps grouped: all up to the trees; the schematic. Then the render and the world export.
    segments: [["buildings", 7], ["schematic", 1], ["render", 1], ["world", 1]],
  },
};

/** Where step ``index`` of tab ``tab``'s run starts, in percent of the run. */
function stepStart(tab, index) {
  const weights = Object.values(RUN_STEPS[tab].weights);
  const sum = (list) => list.reduce((total, weight) => total + weight, 0);
  return (sum(weights.slice(0, index)) / sum(weights)) * 100;
}

/** Tab ``tab``'s run-bar segments, in step order: ``{code, start, end}`` in percent of the run (the language files
 *  name each code). */
function runSegments(tab) {
  let index = 0;
  return RUN_STEPS[tab].segments.map(([code, count]) => (
    { code, start: stepStart(tab, index), end: stepStart(tab, index += count) }
  ));
}

/** A run's report on tab ``tab``, as the bar's milestone: ``{value, softTarget, creepRate, detail}``, with no soft target
 *  at a step's end. Construction reports ``completed`` as the index of the step it's in, and how far through it. */
function runReport(tab, { step, completed, total }) {
  let detail = null;
  let told = false;   // how far through its step it is, so there's nothing to creep toward
  if (step === "construct") {
    const current = Math.min(Math.floor(completed), CONSTRUCT_WEIGHTS.length - 1);
    if (completed < total) detail = TEXT.stepDetails.build.construct[current];
    told = completed > current;
    [step, completed, total] = [`construct.${current}`, completed - current, 1];
  } else if (step in EXTRACT_DETAILS) {
    // A sheet reports each of its n pieces twice, drawn and arranged, and its end: 2n + 1 (tools/contact_sheet.py).
    const arranging = step.endsWith("_sheet") && completed >= (total - 1) / 2;
    detail = TEXT.stepDetails.extract[EXTRACT_DETAILS[step] + (arranging ? 1 : 0)];
  }
  const index = Object.keys(RUN_STEPS[tab].weights).indexOf(step);
  const start = stepStart(tab, index);
  const share = stepStart(tab, index + 1) - start;
  const value = start + (completed / total) * share;
  if (told || completed >= total) return { value, softTarget: null, detail };
  const ahead = (share / total) * CREEP_HEADROOM;
  return { value, softTarget: value + ahead, creepRate: Math.min(CREEP_RATE, CREEP_SHARE / Math.max(ahead, 1)), detail };
}
