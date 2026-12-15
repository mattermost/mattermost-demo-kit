// Default stage header: one label per window, sized to the window below it.
// A demo can replace it with its own page (stage.header.html).
import type {DemoConfig} from '../types.ts';

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]!));

export function headerHtml(cfg: DemoConfig): string {
    const cols = cfg.stage.windows.map((w) => `${w.w}px`).join(' ');
    const cells = cfg.stage.windows.map((w) => {
        const l = w.label ?? {};
        const title = l.title ?? (w.kind === 'mattermost' ? cfg.stack.servers[w.server!].site_name : w.name);
        const sub = l.subtitle ?? (w.kind === 'mattermost' ? cfg.cast[w.user!]?.name ?? w.user : '');
        const badge = l.badge ? `<div class="badge" style="background:${esc(l.color ?? '#1c58d9')}">${esc(l.badge)}</div>` : '';
        const narrow = w.w < 600;
        return `<div class="cell${narrow ? ' narrow' : ''}"><div><div class="title">${esc(title)}</div>` +
            `${sub ? `<div class="sub">${esc(sub)}</div>` : ''}</div>${badge}</div>`;
    }).join('');
    return `<!doctype html><meta charset="utf-8"><title>stage header</title>
<style>
  html, body { margin: 0; height: 100%; background: #0b1220; overflow: hidden; }
  body { display: grid; grid-template-columns: ${cols}; font-family: "Open Sans", "Noto Sans", "DejaVu Sans", sans-serif; }
  .cell { display: flex; align-items: center; justify-content: space-between; padding: 0 36px; color: #e8edf5; border-left: 1px solid #1e2a3d; }
  .cell:first-child { border-left: 0; }
  .cell.narrow { justify-content: center; text-align: center; padding: 0 12px; }
  .title { font-size: 30px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; }
  .narrow .title { font-size: 16px; letter-spacing: .22em; color: #9fb0c8; }
  .sub { font-size: 17px; color: #9fb0c8; margin-top: 4px; letter-spacing: .02em; }
  .badge { font-size: 17px; font-weight: 800; letter-spacing: .14em; padding: 9px 16px; border-radius: 4px; color: #fff; }
</style>
${cells}
`;
}
