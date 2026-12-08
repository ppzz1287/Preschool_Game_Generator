/* Shared lifecycle for generated games. Owns timers, never task rules or progress. */
(() => {
  'use strict';
  if (window.gameRuntime?.version === 'timer-epoch-v1') return;
  const timeout = window.setTimeout.bind(window), interval = window.setInterval.bind(window);
  const clear = window.clearTimeout.bind(window);
  const timers = new Map();
  let epoch = 0, cancelled = 0;
  const cancel = id => { timers.delete(id); clear(id); };
  function schedule(fn, delay, args, repeating) {
    if (typeof fn !== 'function') throw new TypeError('Game timers require function callbacks');
    const registeredEpoch = epoch;
    let id;
    const invoke = () => {
      if (!repeating) timers.delete(id);
      if (registeredEpoch !== epoch) return;
      fn(...args);
    };
    id = (repeating ? interval : timeout)(invoke, delay);
    timers.set(id, { epoch: registeredEpoch, repeating });
    return id;
  }
  window.setTimeout = (fn, delay, ...args) => schedule(fn, delay, args, false);
  window.setInterval = (fn, delay, ...args) => schedule(fn, delay, args, true);
  window.clearTimeout = window.clearInterval = cancel;
  function reset() {
    epoch++;
    cancelled += timers.size;
    for (const id of timers.keys()) clear(id);
    timers.clear();
  }
  Object.defineProperty(window, 'gameRuntime', {
    value: Object.freeze({ version: 'timer-epoch-v1', reset,
      snapshot: () => ({ epoch, pendingTimers: timers.size, cancelledTimers: cancelled }) }),
    writable: false, configurable: false
  });
  // Capture before the generated handler resets state or starts new timers.
  document.addEventListener('click', event => {
    if (event.target instanceof Element && event.target.closest(
      '#restart,#restart2,#overlayRestart,#again,[data-action="restart"]')) reset();
  }, true);
})();
