// Real pointer input only. Trial clicks choose a painted SVG target, never force events.
export async function pointer(locator, touch = false) {
  if (await locator.count() !== 1) throw new Error('TARGET_NOT_UNIQUE');
  const method = touch ? 'tap' : 'click';
  const isSvg = await locator.evaluate(e => e instanceof SVGElement);
  let chosen = locator, adaptation = { adapter: 'element' };
  try {
    await locator[method]({ trial: true, timeout: isSvg ? 400 : 5000 });
  } catch (error) {
    if (!isSvg) throw error;
    const children = locator.locator('rect,circle,ellipse,path,polygon,line,text');
    for (let i = 0; i < Math.min(await children.count(), 40); i++) {
      const target = children.nth(i);
      const painted = await target.evaluate(e => {
        const s = getComputedStyle(e);
        let opacity = 1;
        for (let n = e; n instanceof Element; n = n.parentElement) opacity *= Number(getComputedStyle(n).opacity);
        return opacity > .05 && s.visibility !== 'hidden' && s.display !== 'none' &&
          (s.fill !== 'none' || s.stroke !== 'none');
      });
      if (!painted) continue;
      try {
        await target[method]({ trial: true, timeout: 250 });
        chosen = target;
        adaptation = { adapter: 'painted_svg_descendant', index: i };
        break;
      } catch { /* continue searching the same control, without dispatching an event */ }
    }
    if (chosen === locator) throw error;
  }
  await chosen[method]();
  return adaptation;
}

export async function restartControl(frame, touch = false) {
  const candidates = ['#restart', '#restart2', '#overlayRestart', '#again', '[data-action="restart"]'];
  const errors = [];
  for (const selector of candidates) {
    const locator = frame.locator(selector);
    if (await locator.count() !== 1 || !await locator.isVisible() || !await locator.isEnabled()) continue;
    try { return { selector, ...await pointer(locator, touch) }; }
    catch (error) { errors.push({ selector, error: String(error).slice(0, 150) }); }
  }
  throw new Error('NO_OPERABLE_RESTART: ' + JSON.stringify(errors));
}
