// What every part of the page uses: finding elements, making them, dragging, and the error dialog.

"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const clamp = (value, min, max) => Math.min(Math.max(value, min), max);

/** A new ``tag`` element with ``properties``, ``data`` being its data- attributes, and ``children``. */
function make(tag, { data = {}, ...properties } = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  Object.assign(element.dataset, data);
  element.append(...children);
  return element;
}

/** A button that opens and closes ``panel``, worded as it goes: ``onPress()`` as it's pressed. Returns what opens or
 *  closes it from code. */
function setUpDisclosure(button, panel, onPress = () => {}) {
  const show = (open) => {
    button.ariaExpanded = open;
    $("span", button).dataset.text = open ? "form.fewer" : "form.more";
    translate(button);
    panel.classList.toggle("open", open);
    panel.inert = !open;   // closed, its fields can't take focus
  };
  button.addEventListener("click", () => {
    show(button.ariaExpanded !== "true");
    onPress();
  });
  return show;
}

/** Follow the drag that ``event`` starts on ``root``: ``onMove(event)`` as it goes, ``onEnd(event)`` as it's let go. */
function drag(root, event, onMove, onEnd) {
  const end = (last) => {
    root.removeEventListener("pointermove", onMove);
    root.removeEventListener("pointerup", end);
    onEnd(last);
  };
  root.setPointerCapture(event.pointerId);
  root.addEventListener("pointermove", onMove);
  root.addEventListener("pointerup", end);
}

/** Show the error dialog. */
function showError({ title, message }) {
  const dialog = $("#error-dialog");
  $("h2", dialog).textContent = title;
  $("p", dialog).textContent = message;
  dialog.showModal();
}
